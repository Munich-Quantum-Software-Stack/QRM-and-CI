# cmake_project_version(path) extracts the `project(... VERSION x.y.z ...)` version from a
# CMakeLists.txt, skipping unrelated VERSION uses (e.g. cmake_minimum_required).
cmake_project_version = $(shell awk '/^[[:space:]]*VERSION[[:space:]]+[0-9]/{print $$2; exit}' $(1))

IMAGE_NAME_STANDALONE ?= qrmcid-standalone
IMAGE_TAG_STANDALONE ?= $(call cmake_project_version,apps/standalone/CMakeLists.txt)
DOCKERFILE_STANDALONE ?= apps/standalone/Dockerfile

# Optional: set to a GitHub token (e.g. `make docker-build-standalone
# GITHUB_TOKEN=ghp_...`) to authenticate the builder's FetchContent git clones
# over HTTPS. Needed whenever the build environment cannot clone the MQSS
# repositories anonymously. Left empty, the clones stay unauthenticated.
GITHUB_TOKEN ?=

export GITHUB_TOKEN

comma := ,
# Only passed to `docker build` when GITHUB_TOKEN is set, so a plain
# `make docker-build-standalone` builds without a secret mount at all.
GITHUB_TOKEN_SECRET_ARG = $(if $(GITHUB_TOKEN),--secret id=github_token$(comma)env=GITHUB_TOKEN)

.PHONY: docker-build-standalone docker-run-standalone docker-clean-standalone

docker-build-standalone:
	docker build $(GITHUB_TOKEN_SECRET_ARG) -f $(DOCKERFILE_STANDALONE) -t $(IMAGE_NAME_STANDALONE):$(IMAGE_TAG_STANDALONE) .

docker-run-standalone:
	docker run --rm -it $(IMAGE_NAME_STANDALONE):$(IMAGE_TAG_STANDALONE)

docker-clean-standalone:
	docker rmi $(IMAGE_NAME_STANDALONE):$(IMAGE_TAG_STANDALONE) 2>/dev/null || true
