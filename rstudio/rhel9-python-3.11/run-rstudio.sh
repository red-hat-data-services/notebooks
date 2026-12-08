#!/usr/bin/env bash

# Load bash libraries
SCRIPT_DIR=$(dirname -- "$0")
source ${SCRIPT_DIR}/utils/*.sh

# CWE-306 (RHAIENG-5643): rserver must not bind all interfaces. rserver
# resolves --www-address via getaddrinfo, which fails for 127.0.0.1 in
# IPv6-only environments (AI_ADDRCONFIG), so pick the loopback family that
# is actually configured here and align the nginx upstream to the same
# address (run-nginx.sh rewrites it from RSTUDIO_NGINX_UPSTREAM).
if [ -f /proc/net/if_inet6 ] && [ "$(cat /proc/sys/net/ipv6/conf/all/disable_ipv6 2>/dev/null)" != "1" ]; then
    export RSTUDIO_WWW_ADDRESS="::1"
    export RSTUDIO_NGINX_UPSTREAM="[::1]:8787"
else
    export RSTUDIO_WWW_ADDRESS="127.0.0.1"
    export RSTUDIO_NGINX_UPSTREAM="127.0.0.1:8787"
fi

# Start nginx and supervisord
run-nginx.sh &
/usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf &


# Add .bashrc for custom promt if not present
if [ ! -f "/opt/app-root/src/.bashrc" ]; then
  echo 'PS1="\[\033[34;1m\][\$(pwd)]\[\033[0m\]\n\[\033[1;0m\]$ \[\033[0m\]"' > /opt/app-root/src/.bashrc
fi

# Create lib folders if it does not exist
mkdir -p  /opt/app-root/src/Rpackages/4.4
for package in /opt/app-root/bin/Rpackages/4.4/*/;
do
  package_folder=$(basename "$package")
  if [ ! -d "/opt/app-root/src/Rpackages/4.4/$package_folder" ]; then
    cp -r /opt/app-root/bin/Rpackages/4.4/$package_folder /opt/app-root/src/Rpackages/4.4/
  fi
done  
# rstudio terminal can't see environment variables set by the container runtime;
# so we set all env variables to the Renviron.site config file. For kubectl, we need the KUBERNETES_* env vars at least.
# Also, we store proxy-related env vars lowercased by key so RStudio projects work with proxy by default
env >> /usr/lib64/R/etc/Renviron.site
env | grep "^HTTP_PROXY=" | tr '[:upper:]' '[:lower:]' >> /usr/lib64/R/etc/Renviron.site
env | grep "^HTTPS_PROXY=" | tr '[:upper:]' '[:lower:]' >> /usr/lib64/R/etc/Renviron.site
env | grep "^NO_PROXY=" | tr '[:upper:]' '[:lower:]' >> /usr/lib64/R/etc/Renviron.site

export USER=$(whoami)

# Initilize access logs for culling
echo '[{"id":"rstudio","name":"rstudio","last_activity":"'$(date -Iseconds)'","execution_state":"running","connections":1}]' > /var/log/nginx/rstudio.access.log

# Create RStudio launch command
launch_command=$(python /opt/app-root/bin/setup_rstudio.py)

echo $launch_command

start_process $launch_command
