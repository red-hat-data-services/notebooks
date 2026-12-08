# AI Agents Guide for OpenDataHub Notebooks

This document provides comprehensive instructions for AI agents working with the OpenDataHub Notebooks repository. It outlines the project structure, development workflows, and best practices for contributing to this containerized notebook environment project.

## Project Overview

The OpenDataHub Notebooks repository provides a collection of containerized notebook environments tailored for data analysis, machine learning, research, and coding within the OpenDataHub ecosystem. The project includes:

- **Jupyter Notebooks**: Various flavors (minimal, datascience, pytorch, tensorflow, trustyai)
- **Code Server**: VS Code-based development environments
- **RStudio**: R development environments
- **Runtime Images**: For pipeline execution with Elyra
- **Base Images**: CUDA and ROCm GPU-accelerated base images

## Repository Structure

### Key Directories

```
.
├── .github/ # GitHub-specific configuration (workflows, issue templates, etc.)
├── jupyter/ # Jupyter Notebook image definitions, organized by flavor and accelerator
│ ├── datascience/
│ ├── minimal/
│ ├── pytorch/
│ ├── pytorch+llmcompressor/
│ ├── rocm/
│ │ ├── pytorch/
│ │ └── tensorflow/
│ ├── tensorflow/
│ ├── trustyai/
├── runtimes/ # container images that Elyra plugin uses to execute pipeline nodes
│ ├── datascience/
│ ├── minimal/
│ ├── pytorch/
│ ├── pytorch+llmcompressor/
│ ├── rocm-pytorch/
│ ├── rocm-tensorflow/
│ └── tensorflow/
├── codeserver/ # Code-Server (VS Code in the browser) image definitions and configs
│ ├── ubi9-python-3.11/
├── rstudio/ # RStudio image definitions and configs
│ └── rhel9-python-3.11/
├── ci/ # Continuous Integration scripts, checks, and configuration
├── cuda/ # CUDA-specific files (NVIDIA GPU support), e.g., repo files, licenses
├── manifests/ # Kubernetes manifests for deploying the images
├── scripts/
├── tests/
├── README.md
├── Makefile # Build orchestration tool for local development
└── …
```

## Development Workflow

### Prerequisites

When working with this project, ensure these tools are available:
- **Container Runtime**: podman/docker
- **Python**: 3.14 (required)
- **Package Manager**: uv (preferred) or pipenv
- **Build System**: make (gmake on macOS)
- **Version Control**: git with proper signing
- **pinact**: for GitHub Actions SHA pinning (`brew install pinact`)

### Build Process

The project uses a Makefile-based build system:

```bash
# Build a specific workbench
make ${WORKBENCH_NAME} -e IMAGE_REGISTRY=quay.io/${YOUR_USER}/workbench-images -e RELEASE=2023x

# Example builds
make jupyter-minimal-ubi9-python-3.12
make jupyter-datascience-ubi9-python-3.12
make jupyter-pytorch-cuda-ubi9-python-3.12
```

### Testing Framework

The project uses pytest with testcontainers for container testing:

```bash
# Setup environment
uv venv --python $(which python3.14)
uv sync --locked

# Run tests
make test # Non-container tests
make test-${NOTEBOOK_NAME} # Specific notebook tests
```

## Agent Instructions

### General Guidelines

- Avoid unnecessary complexity: Aim for the simplest solution that works, while keeping the code clean.
- Avoid obvious comments: Only add comments to explain especially complex code blocks.
- Maintain code consistency: Follow existing code patterns and architecture.
- Maintain locality of behavior: Keep code close to where it's used.
- Make small, focused changes, unless explicitly asked otherwise.
- Keep security in mind: Avoid filtering sensitive information and running destructive commands.
- When in doubt about something, ask the user.

### When Working with This Repository

1. **Understand the Inheritance Model**: Notebook images inherit from parent images in a hierarchical structure:
   - Minimal → DataScience → Specialized (PyTorch, TensorFlow, TrustyAI)
   - Always check parent dependencies before adding new packages

2. **Package Management**:
   - Use `pyproject.toml` and `pylock.toml` for Python dependencies
   - Always regenerate lock files after dependency changes by running `make refresh-lock-files`

3. **Testing**:
   - Run `make test` and analyze logs

#### Modifying Existing Images

1. **Check Dependencies**:
   - Review parent image changes
   - Test downstream images
   - Update version compatibility files

2. **Security Updates**:
   - Scan for vulnerabilities using `ci/security-scan/`
   - Test with security scanning tools

### Code Quality Standards

1. **Python Code**:
   - Follow PEP 8 style guidelines
   - Use type hints where appropriate
   - Run `ruff` for linting
   - Use `pyright` for type checking

2. **Dockerfiles**:
   - Minimize layers
   - Follow security best practices

3. **Documentation**:
   - Update README files for new features
   - Add inline comments for complex logic
   - Update this Agents.md file for new patterns

### Testing Guidelines

1. **Unit Tests**: Use pytest for Python code testing
2. **Container Tests**: Use testcontainers for integration testing
3. **Browser Tests**: Use Playwright for UI testing (see `tests/browser/`)
4. **Manual Tests**: Document manual testing procedures in `tests/manual/`

### CI/CD Integration

The project uses GitHub Actions for:
- Automated testing
- Security scanning
- Dependency updates
- Image building and publishing

Key CI files:
- `.github/workflows/` - GitHub Actions workflows
- `ci/` - Custom CI scripts and configurations

**CI failure triage:** For recurring Build Notebooks / hermetic failures on
`rhoai-2.25` (especially `dnf` NEVR conflicts that mean Hermeto RPM pins are
stale), see [docs/ci-failure-triage.md](docs/ci-failure-triage.md). Relock RPMs
with the **RPM Lock Files Renewal Action**
(`.github/workflows/rpms-lock-renewal.yaml`) — keep that separate from pylock
updates.

### Deployment

1. **Local Development**:
```bash
podman run -it -p 8888:8888 quay.io/opendatahub/workbench-images:jupyter-minimal-ubi9-python-3.12-latest
```

2. **Kubernetes/OpenShift**:
```bash
make deploy9-${NOTEBOOK_NAME} # Deploy
make test-${NOTEBOOK_NAME} # Test
make undeploy9-${NOTEBOOK_NAME} # Cleanup
```

## Troubleshooting

### Common Issues

1. **Build Failures**:
   - Verify dependency versions
   - Review Dockerfile syntax
   - Hermetic `dnf` conflicts (`cannot install both … from @System`) usually mean
     stale `rpms.lock.yaml` vs a newer floating base image — see
     [docs/ci-failure-triage.md](docs/ci-failure-triage.md)

2. **Test Failures**:
   - Ensure container runtime is running
   - Check test environment setup
   - Review test logs for specific errors

3. **Dependency Conflicts**:
   - Use `uv` for dependency resolution
   - Check version compatibility files
   - Test with minimal dependencies first

### Getting Help

1. **Documentation**: Check `docs/` directory for detailed guides (including
   [docs/ci-failure-triage.md](docs/ci-failure-triage.md) for CI)
2. **Issues**: Report issues on GitHub with detailed reproduction steps
3. **Community**: Engage with OpenDataHub community for support

## Best Practices Summary

1. **Always test changes** in isolated environments before committing
2. **Follow the inheritance model** when adding dependencies
3. **Update documentation** alongside code changes
4. **Use semantic versioning** for releases
5. **Maintain backward compatibility** when possible
6. **Security first** - scan images and update dependencies regularly
7. **Performance optimization** - use multi-stage builds and minimal base images

## Contributing

When contributing to this project:

1. **Fork and branch** from main (ODH) or push a same-repo branch (RHDS/RHOAI)
2. **Stage and commit carefully**:
   - Stage explicitly: `git add <file1> <file2> ...`. Do **NOT** use `git add -A`,
     `git add .`, or `git add --all` — these sweep in whatever else is sitting in
     the tree (scratch files, unrelated in-progress edits, generated artifacts,
     secrets) with no chance to notice until it's already committed.
   - For genuine bulk-regen output where hand-listing every path is impractical
     (lockfiles from `make refresh-lock-files`, `.tekton/` pipeline regen,
     imagestream manifest updates), a scoped pathspec is fine — but only right
     after checking `git status`/`git diff --stat` for that scope so you know
     exactly what it matches, using a tight pattern anchored to a shared prefix
     and suffix (e.g. `git add .tekton/odh-*-pull-request.yaml`, not
     `git add .tekton/*` or `git add .`).
   - Before committing, re-run `git status` and skim `git diff --cached` for the
     staged paths — `git status` only shows which paths are staged, not which
     hunks, so a file you explicitly staged can still carry an unrelated edit.
     If the changed set is short enough to read at a glance, just spell out the
     filenames — a glob earns its keep only when the set is too large to
     enumerate by hand.
3. **Write clear commit messages**
4. **Add tests** for new functionality
5. **Update documentation**

**RHDS (`red-hat-data-services/notebooks`):** Open PRs from branches pushed to
`red-hat-data-services/notebooks`, not from forks. Fork PRs still schedule
subscription and AIPCC registry builds, but those jobs fail without repo secrets.
See [CONTRIBUTING.md](CONTRIBUTING.md#contributing-from-branches-vs-forks).

For detailed contribution guidelines, see [CONTRIBUTING.md](CONTRIBUTING.md).

---

*This document should be updated as the project evolves. AI agents working with this repository should refer to this guide for consistent and effective contributions.*

## Release branch context

- This checkout is the `rhoai-2.25` release branch.
- Use `PRODUCT=rhoai` for local builds and tests.
- Make the smallest release-appropriate change; do not port unrelated `main` changes.
- Prefer backporting an existing upstream fix when one exists.
- Keep generated files, lockfiles, and manifests consistent with this branch.

## Package sources

- Prefer public PyPI.
- If the latest package update is not available on public PyPI, check the AIPCC index.

## AIPCC package requests

When asked to request AIPCC to onboard a new package, fill out and submit the [AIPCC package request form](https://team-tracker.apps.int.spoke.prod.us-west-2.aws.paas.redhat.com/#/product-builds/package-request). Use the request details provided by the user; ask for any required information that is missing before submitting.

For a package update in a frozen RHOAI index, follow [Updating Packages in Frozen Wheel Indexes](https://docs.aipcc.redhat.com/ecosystems/policy-updating-packages-in-frozen-indexes/).

Use this exact workflow:

1. Create the RHAI Jira request in the `RHAI` project, not `RHAIENG`.
2. Create the fondue merge request in `redhat/rhel-ai/wheels/fondue`.
3. Do **not** use the historical `redhat/rhel-ai/rhai/pipeline` repository for frozen-index updates.
4. Link the Jira request and fondue merge request to each other.
5. Use the GitLab API, not the browser.
6. Run the applicable fondue linter before pushing or opening the merge request.
7. If the policy requires a Slack notification, use the Slack MCP/API connection configured for this workspace for read only. Draft the Slack message and identify the channel, but do not send it automatically.

There is currently no dedicated fondue branch for RHOAI 2.25; confirm the target with AIPCC before opening a frozen-index MR.

## Git hosting

- Upstream repository: <https://github.com/opendatahub-io/notebooks>
- Downstream production repository: <https://github.com/red-hat-data-services/notebooks>
- konflux-release-data: <https://gitlab.cee.redhat.com/releng/konflux-release-data.git>
- konflux-central: <https://github.com/red-hat-data-services/konflux-central.git>
- odh-konflux-central: <https://github.com/opendatahub-io/odh-konflux-central.git>

## Rebuilding a Konflux image via PR comment

To trigger a Konflux rebuild of a specific component, post a PR comment with that component's `on-comment` trigger, read from the matching `.tekton/*-pull-request.yaml` file's `pipelinesascode.tekton.dev/on-comment` annotation. Do not guess; look it up.

Post one trigger comment at a time, each as a separate PR comment. Never combine multiple triggers. If rebuilding several components, post each comment one by one, waiting for each to be created before posting the next.

`/build-konflux` always rebuilds all components in the PR; a component-specific comment rebuilds only that one.
