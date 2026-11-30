# Deploy Parcel Market with Azure DevOps

The Ollama pipeline publishes the model image to Azure Container Registry. The Build pipeline tests and publishes the shop and assistant images, then records all three digests in its deployment artifact. The Release pipeline deploys a selected build to the Dev Web App and verifies the storefront and Ollama over HTTPS.

## Azure resources and access

1. Use an Azure Container Registry that the build agent and Web App can reach. Record its registry name, without the domain.
2. Use a dedicated **Linux Web App** with **Container** publishing and **sidecar support**. For an existing Linux custom container, enable sidecars under **Deployment Center → Containers**. The .NET image is the main container on port 8080. The Python and Ollama images run as sidecars.
3. In the Web App's **Identity** settings, enable **System assigned**. At the registry scope, authorize this identity to pull the images. Use **AcrPull** for a standard RBAC registry or **Container Registry Repository Reader** for an ABAC-enabled registry.
4. In Azure DevOps, create an **Azure Resource Manager** service connection using **Workload identity federation** and name it `parcel-market-azure`. Grant its identity registry read access, image push access, and **Website Contributor** on the target Web App. Use **AcrPush** for standard RBAC or **Container Registry Repository Writer** for ABAC. Authorize Build, Ollama, and Release to use the connection.
5. Size the App Service plan for one .NET container, one Python container, and `qwen2.5:0.5b` on CPU. The release agent needs HTTPS access to the Web App for the smoke test. For a private or authenticated app, run verification from an agent with access or provide an authenticated smoke test.

References for [sidecar configuration](https://learn.microsoft.com/en-us/azure/app-service/configure-sidecar), [Azure workload identity federation](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/connect-to-azure), and [ACR identity roles](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-authentication-managed-identity).

## Connect the Ollama pipeline

Create a GitHub YAML pipeline named **Parcel Market Ollama** with [`/azure-pipelines/ollama.yml`](../azure-pipelines/ollama.yml). Set `ACR_NAME` to the same registry name as Build and run it once manually from the branch being deployed. The hosted agent pushes the `linux/amd64` image straight to ACR. The image includes the model files so Ollama can serve requests after deployment without an additional model pull.

Ollama runs automatically for changes to its Dockerfile or pipeline YAML on `main`. The ACR tag is `dockerfile-<Git blob ID of the Ollama Dockerfile>`. Build uses that tag to find the matching digest. If one commit changes both the Dockerfile and the app, wait for Ollama to publish before queuing or rerunning Build for that commit.

## Connect the Build pipeline

In the Azure DevOps project, go to **Pipelines → New pipeline → GitHub** and authorize the Parcel Market repository with the Azure Pipelines GitHub App. Choose **Existing Azure Pipelines YAML file**, select the branch containing this guide, then select [`/azure-pipelines/build.yml`](../azure-pipelines/build.yml). Save the pipeline as **Parcel Market Build**. Under pipeline variables, set `ACR_NAME` and run the pipeline.

Pushes to `main` and `feat/interview-demo` trigger Build when they change application code, tests, SQLite scripts, RAG policies, or the app build and container configuration. The Microsoft-hosted `ubuntu-latest` agent builds and verifies the .NET and Python images, then pushes those same images.

To verify the build before setting up ACR, save the pipeline and uncheck **Publish images to Azure Container Registry** when starting a manual run. If validation requires the service connection while saving, select **Save without validating** first. The manual run still builds and tests on the Microsoft-hosted agent. Select a build with an ACR publishing step and a `deployment` artifact when running Release.

The `deployment` artifact contains `manifest.json` and `release.sh`. The shop and assistant images are tagged with the build ID. The manifest identifies both app images and the previously published Ollama image by digest.

## Connect the Release pipeline

Under **Pipelines → Environments**, create `parcel-market-dev` with resource type **None**. Azure DevOps uses the environment to record deployment history. The release task finds the Web App using the configured resource group and app name.

Create a GitHub YAML pipeline named **Parcel Market Release**. Select [`/azure-pipelines/release.yml`](../azure-pipelines/release.yml) from the same branch. Set these variables for the Dev target.

| Variable | Value |
| --- | --- |
| `RESOURCE_GROUP` | Resource group containing the Web App |
| `WEBAPP_NAME` | Web App resource name |
| `ACR_NAME` | Same registry name used by Build |

Set the default branch of each pipeline definition to the branch containing its YAML. The `source` in Release must match the exact name **Parcel Market Build** in the same Azure DevOps project. Run Release manually and use the **Resources** picker to select a successful Build. The `Deploy_Dev` stage downloads that Build's artifact, deploys its images, and waits until the Web App serves that build ID, a live Ollama answer, and citations to both the order and policy.

You can also use the artifact in **Pipelines → Releases**. Add the Build as the artifact source with source alias `_parcelBuild`. In an empty stage, add an **Azure CLI** task with Bash and the same service connection. Set the three Release variables above and use this script.

```bash
set -euo pipefail
export EXPECTED_BUILD_ID='$(Release.Artifacts._parcelBuild.BuildId)'
bundle='$(System.DefaultWorkingDirectory)/_parcelBuild/deployment'
bash "$bundle/release.sh" "$bundle/manifest.json"
```

Run one Release path for each deployment.

## Verify and troubleshoot

The Azure CLI task prints the verified HTTPS endpoint after release. Open it and run **Delivery and return**. The trace should show **Ollama** and both citations.

- Release sets a 15-second Ollama request timeout and keeps the model loaded for 30 minutes after use. If Ollama times out or returns an invalid plan, the assistant uses its built-in planner with the same order and policy tools. The release smoke check still requires a successful Ollama plan.
- A successful health check confirms the selected .NET image. The chat check additionally verifies the Python and Ollama containers.
- The shop seeds SQLite into its container's local `/data` directory. A replaced store container starts with a fresh demo database.
- If image pulls fail, check **Deployment Center** container logs, the Web App's registry access, and the registry's authorization mode.
- If Azure DevOps reports that hosted parallelism has not been granted, request the Microsoft-hosted grant or configure an agent pool with the tools used by the pipeline. See [Microsoft-hosted agents and quotas](https://learn.microsoft.com/en-us/azure/devops/pipelines/agents/hosted).
