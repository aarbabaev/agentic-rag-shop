#!/usr/bin/env bash
set -euo pipefail

: "${ACR_NAME:?Set ACR_NAME to the name of the Azure Container Registry}"
: "${RELEASE_BUILD_ID:?Azure Pipelines must supply the build ID}"
: "${RELEASE_COMMIT:?Azure Pipelines must supply the source revision}"
: "${ARTIFACT_DIR:?Set the build artifact output directory}"
: "${COMPOSE_PROJECT_NAME:?Set the Compose project name used to tag the built images}"
[[ "$ACR_NAME" =~ ^[a-zA-Z0-9]{5,50}$ && "$RELEASE_BUILD_ID" =~ ^[0-9]+$ && "$RELEASE_COMMIT" =~ ^[a-f0-9]{40}$ ]]

registry=$(az acr show --name "$ACR_NAME" --query loginServer --output tsv)
test -n "$registry"

ollama_dockerfile=deploy/azure/ollama.Dockerfile
model=$(sed -n 's/^ARG OLLAMA_MODEL=//p' "$ollama_dockerfile")
if [[ ! "$model" =~ ^qwen2[.]5:(0[.]5b|3b)$ ]]; then
    echo 'The Ollama Dockerfile must define a supported OLLAMA_MODEL.' >&2
    exit 1
fi
ollama_tag="dockerfile-$(git rev-parse "HEAD:$ollama_dockerfile")"
ollama_image="parcel-market/ollama:$ollama_tag"
if ! ollama_digest=$(az acr repository show --name "$ACR_NAME" --image "$ollama_image" --query digest --output tsv) ||
    [[ ! "$ollama_digest" =~ ^sha256:[a-f0-9]{64}$ ]]; then
    printf 'Could not resolve %s/%s.\n' "$registry" "$ollama_image" >&2
    echo "Check ACR access and run Parcel Market Ollama for this Dockerfile before publishing the app." >&2
    exit 1
fi
ollama="$registry/parcel-market/ollama@$ollama_digest"

az acr login --name "$ACR_NAME" --output none

publish_image() {
    local service=$1 repository image reference
    repository="$registry/parcel-market/$service"
    image="$repository:$RELEASE_BUILD_ID"
    docker tag "${COMPOSE_PROJECT_NAME}-$service" "$image" >&2
    docker push "$image" >&2
    reference=$(docker image inspect "$image" --format '{{range .RepoDigests}}{{println .}}{{end}}' |
        awk -v prefix="$repository@" 'index($0, prefix) == 1 { print; exit }')
    if [[ ! "$reference" =~ @sha256:[a-f0-9]{64}$ ]]; then
        echo "No remote digest was recorded for $image." >&2
        return 1
    fi
    printf '%s\n' "$reference"
}

store=$(publish_image store)
assistant=$(publish_image assistant)

mkdir -p "$ARTIFACT_DIR"
jq -n --arg buildId "$RELEASE_BUILD_ID" --arg commit "$RELEASE_COMMIT" --arg model "$model" \
    --arg store "$store" --arg assistant "$assistant" --arg ollama "$ollama" \
    '{buildId:$buildId, commit:$commit, model:$model, images:{store:$store, assistant:$assistant, ollama:$ollama}}' \
    > "$ARTIFACT_DIR/manifest.json"
cp deploy/azure/release.sh "$ARTIFACT_DIR/release.sh"
