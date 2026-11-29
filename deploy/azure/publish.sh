#!/usr/bin/env bash
set -euo pipefail

: "${ACR_NAME:?Set ACR_NAME to the name of the Azure Container Registry}"
: "${RELEASE_BUILD_ID:?Azure Pipelines must supply the build ID}"
: "${RELEASE_COMMIT:?Azure Pipelines must supply the source revision}"
: "${ARTIFACT_DIR:?Set the build artifact output directory}"
[[ "$ACR_NAME" =~ ^[a-zA-Z0-9]{5,50}$ && "$RELEASE_BUILD_ID" =~ ^[0-9]+$ && "$RELEASE_COMMIT" =~ ^[a-f0-9]{40}$ ]]

registry=$(az acr show --name "$ACR_NAME" --query loginServer --output tsv)
test -n "$registry"
az acr login --name "$ACR_NAME" --output none

publish_image() {
    local service=$1 dockerfile=$2 repository image reference
    shift 2
    repository="$registry/parcel-market/$service"
    image="$repository:$RELEASE_BUILD_ID"
    docker build --platform linux/amd64 --file "$dockerfile" --tag "$image" "$@" . >&2
    docker push "$image" >&2
    reference=$(docker image inspect "$image" --format '{{range .RepoDigests}}{{println .}}{{end}}' |
        awk -v prefix="$repository@" 'index($0, prefix) == 1 { print; exit }')
    if [[ ! "$reference" =~ @sha256:[a-f0-9]{64}$ ]]; then
        echo "No remote digest was recorded for $image." >&2
        return 1
    fi
    printf '%s\n' "$reference"
}

store=$(publish_image store store/Dockerfile --build-arg "PARCEL_MARKET_BUILD_ID=$RELEASE_BUILD_ID")
assistant=$(publish_image assistant assistant/Dockerfile)
ollama=$(publish_image ollama deploy/azure/ollama.Dockerfile)

mkdir -p "$ARTIFACT_DIR"
jq -n --arg buildId "$RELEASE_BUILD_ID" --arg commit "$RELEASE_COMMIT" \
    --arg store "$store" --arg assistant "$assistant" --arg ollama "$ollama" \
    '{buildId:$buildId, commit:$commit, model:"qwen2.5:3b", images:{store:$store, assistant:$assistant, ollama:$ollama}}' \
    > "$ARTIFACT_DIR/manifest.json"
cp deploy/azure/release.sh "$ARTIFACT_DIR/release.sh"
