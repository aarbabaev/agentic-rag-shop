#!/usr/bin/env bash
set -euo pipefail

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

: "${RESOURCE_GROUP:?Set RESOURCE_GROUP to the Web App resource group}"
: "${WEBAPP_NAME:?Set WEBAPP_NAME to the name of the Web App}"
: "${ACR_NAME:?Set ACR_NAME to the name of the trusted Azure Container Registry}"
: "${EXPECTED_BUILD_ID:?Select an upstream build to release}"
manifest=${1:?Pass the path to the deployment manifest}

build_id=$(jq -er '.buildId | select(type == "string" and test("^[0-9]+$"))' "$manifest")
[[ "$build_id" == "$EXPECTED_BUILD_ID" ]] || fail "The manifest does not belong to the selected build."
model=$(jq -er '.model | select(. == "qwen2.5:0.5b" or . == "qwen2.5:3b")' "$manifest")
registry=$(az acr show --name "$ACR_NAME" --query loginServer --output tsv)
[[ -n "$registry" ]] || fail "Could not find the configured container registry."

declare -A images
for service in store assistant ollama; do
    image=$(jq -er --arg service "$service" '.images[$service] | strings' "$manifest")
    prefix="$registry/parcel-market/$service@"
    [[ "$image" == "$prefix"* && "${image#"$prefix"}" =~ ^sha256:[0-9a-f]{64}$ ]] ||
        fail "Unexpected image reference for $service."
    images[$service]=$image
done

app=(--name "$WEBAPP_NAME" --resource-group "$RESOURCE_GROUP")
site=$(az webapp show "${app[@]}" --output json)
jq -e '.reserved == true' <<<"$site" >/dev/null || fail "The target Web App must run Linux."
jq -e '.identity.principalId | strings | length > 0' <<<"$site" >/dev/null ||
    fail "Enable the Web App system-assigned managed identity and grant it ACR pull access."
hostname=$(jq -er '.defaultHostName | strings | select(test("^[A-Za-z0-9.-]+$"))' <<<"$site")

mode=$(az webapp config show "${app[@]}" --query linuxFxVersion --output tsv)
[[ "${mode,,}" == "sitecontainers" ]] || fail "Enable sidecar support in the target Web App before release."

containers=$(az webapp sitecontainers list "${app[@]}" --output json)
store_name=$(jq -er '
    [.[] | select((.properties.isMain // .isMain) == true) | (.name | split("/") | last)]
    | if length > 1 then error("Expected one main container") else .[0] // "store" end
' <<<"$containers")
[[ "$store_name" != "ollama" && "$store_name" != "assistant" ]] ||
    fail "The main container name conflicts with a Parcel Market sidecar."

az webapp config appsettings set "${app[@]}" --settings \
    "Store__DataPath=/data/store.db" \
    "Assistant__BaseUrl=http://127.0.0.1:8000" \
    "STORE_URL=http://127.0.0.1:8080" \
    "OLLAMA_URL=http://127.0.0.1:11434" \
    "OLLAMA_MODEL=$model" \
    "OLLAMA_TIMEOUT_SECONDS=15" \
    "OLLAMA_KEEP_ALIVE=30m" --output none

set_container() {
    local name=$1 image=$2 port=$3 main=$4 action=create
    if jq -e --arg name "$name" 'any(.[]; (.name | split("/") | last) == $name)' <<<"$containers" >/dev/null; then
        action=update
    fi
    az webapp sitecontainers "$action" "${app[@]}" --container-name "$name" --image "$image" \
        --target-port "$port" --is-main "$main" --system-assigned-identity true --output none
}

set_container ollama "${images[ollama]}" 11434 false
set_container assistant "${images[assistant]}" 8000 false
set_container "$store_name" "${images[store]}" 8080 true

headers=$(mktemp)
trap 'rm -f "$headers"' EXIT
url="https://$hostname"
deadline=$((SECONDS + 600))
echo "Waiting for build $build_id at $url."
while (( SECONDS < deadline )); do
    if curl --fail --silent --max-time 8 --dump-header "$headers" --output /dev/null "$url/healthz" &&
        awk -v expected="$build_id" 'tolower($1) == "x-parcel-market-build:" { sub(/\r$/, "", $2); if ($2 == expected) found=1 } END { exit !found }' "$headers"; then
        break
    fi
    sleep 5
done
(( SECONDS < deadline )) || fail "The Web App did not serve the selected build. Check container and ingress logs."

deadline=$((SECONDS + 240))
while (( SECONDS < deadline )); do
    if response=$(curl --fail --silent --max-time 70 \
        --header 'Content-Type: application/json' \
        --data '{"message":"When will order NS-1049 arrive and can I return it?"}' "$url/api/chat") &&
        jq -e '.mode == "ollama" and
            any(.citations[]; .url == "/#order-NS-1049") and
            any(.citations[]; .url == "/policies/return-policy.md")' <<<"$response" >/dev/null; then
        echo "Build $build_id is live at $url. Ollama, order retrieval, and policy retrieval passed."
        exit 0
    fi
    sleep 5
done

fail "The storefront is live, but the Ollama and RAG smoke check did not pass."
