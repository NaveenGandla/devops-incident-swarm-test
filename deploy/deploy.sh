#!/bin/bash
# Note: not using 'set -e' so errors are visible and don't kill the terminal

fail() { echo ""; echo "ERROR: $1"; echo "Deployment stopped."; read -p "Press Enter to close..."; exit 1; }

# ============================================
# DevOps Incident Swarm — Azure Deployment
# Run this on test day after logging into Azure
# ============================================

# --- CONFIGURE THESE ON TEST DAY ---
RESOURCE_GROUP="${RESOURCE_GROUP:-<your-resource-group>}"
LOCATION="${LOCATION:-westeurope}"
ACR_NAME="${ACR_NAME:-<youracr>}"
ENVIRONMENT_NAME="incident-swarm-env"
BACKEND_APP_NAME="incident-swarm-backend"
FRONTEND_APP_NAME="incident-swarm-frontend"

# Azure OpenAI (pre-provisioned)
OPENAI_ENDPOINT="${AZURE_OPENAI_ENDPOINT:-https://open-ai-resource-rob.openai.azure.com/}"
OPENAI_DEPLOYMENT="${AZURE_OPENAI_DEPLOYMENT:-gpt-4o-mini}"
OPENAI_API_VERSION="${AZURE_OPENAI_API_VERSION:-2024-08-01-preview}"

# Key Vault (pre-provisioned)
KEYVAULT_NAME="${AZURE_KEYVAULT_NAME:-open-ai-keys-rob}"
KEYVAULT_SECRET="${AZURE_KEYVAULT_SECRET_NAME:-open-ai-key-rob}"
USE_KEYVAULT="${USE_KEYVAULT:-false}"
# ------------------------------------

echo "============================================"
echo "  DevOps Incident Swarm — Azure Deployment"
echo "============================================"
echo "  Resource Group: $RESOURCE_GROUP"
echo "  Location:       $LOCATION"
echo "  ACR:            $ACR_NAME"
echo "============================================"
echo ""

# Resolve project root relative to this script's actual location
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "=== Step 1: Create ACR ==="
# Check if ACR exists in THIS resource group (not globally)
ACR_EXISTS=$(az acr list --resource-group "$RESOURCE_GROUP" --query "[?name=='$ACR_NAME'] | length(@)" -o tsv 2>/dev/null || echo "0")
if [ "$ACR_EXISTS" -gt 0 ]; then
  echo "ACR '$ACR_NAME' already exists in $RESOURCE_GROUP, skipping creation"
else
  echo "Creating ACR '$ACR_NAME' in $RESOURCE_GROUP..."
  az acr create --resource-group "$RESOURCE_GROUP" --name "$ACR_NAME" --sku Basic --admin-enabled true || fail "Failed to create ACR '$ACR_NAME'"
fi
ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv) || fail "Failed to get ACR login server"
ACR_PASSWORD=$(az acr credential show --name "$ACR_NAME" --query "passwords[0].value" -o tsv) || fail "Failed to get ACR password"
echo "ACR login server: $ACR_LOGIN_SERVER"

echo ""
echo "=== Step 2: Login to ACR ==="
az acr login --name "$ACR_NAME" || fail "Failed to login to ACR"

echo ""
echo "=== Step 3: Build & Push Backend ==="
cd "$PROJECT_ROOT/backend"
docker build -t "${ACR_LOGIN_SERVER}/incident-swarm-backend:latest" . || fail "Failed to build backend image"
docker push "${ACR_LOGIN_SERVER}/incident-swarm-backend:latest" || fail "Failed to push backend image"

echo ""
echo "=== Step 4: Build & Push Frontend ==="
cd "$PROJECT_ROOT/frontend"
docker build -t "${ACR_LOGIN_SERVER}/incident-swarm-frontend:latest" . || fail "Failed to build frontend image"
docker push "${ACR_LOGIN_SERVER}/incident-swarm-frontend:latest" || fail "Failed to push frontend image"

echo ""
echo "=== Step 5: Create Container Apps Environment ==="
if az containerapp env show --name "$ENVIRONMENT_NAME" --resource-group "$RESOURCE_GROUP" &>/dev/null; then
  echo "Environment already exists, skipping creation"
else
  az containerapp env create \
    --name "$ENVIRONMENT_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --location "$LOCATION"
fi

echo ""
echo "=== Step 6: Deploy Backend ==="
if az containerapp show --name "$BACKEND_APP_NAME" --resource-group "$RESOURCE_GROUP" &>/dev/null; then
  echo "Backend app exists, updating image..."
  az containerapp update \
    --name "$BACKEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --image "${ACR_LOGIN_SERVER}/incident-swarm-backend:latest"
else
  az containerapp create \
    --name "$BACKEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --environment "$ENVIRONMENT_NAME" \
    --image "${ACR_LOGIN_SERVER}/incident-swarm-backend:latest" \
    --registry-server "$ACR_LOGIN_SERVER" \
    --registry-username "$ACR_NAME" \
    --registry-password "$ACR_PASSWORD" \
    --target-port 8000 \
    --ingress internal \
    --min-replicas 1 \
    --max-replicas 1 \
    --cpu 0.5 \
    --memory 1.0Gi \
    --env-vars \
      AZURE_OPENAI_ENDPOINT="$OPENAI_ENDPOINT" \
      AZURE_OPENAI_DEPLOYMENT="$OPENAI_DEPLOYMENT" \
      AZURE_OPENAI_API_VERSION="$OPENAI_API_VERSION" \
      AZURE_OPENAI_API_KEY="$AZURE_OPENAI_API_KEY" \
      AZURE_KEYVAULT_NAME="$KEYVAULT_NAME" \
      AZURE_KEYVAULT_SECRET_NAME="$KEYVAULT_SECRET" \
      USE_KEYVAULT="$USE_KEYVAULT" \
      LOG_LEVEL="INFO"
fi

BACKEND_FQDN=$(az containerapp show --name "$BACKEND_APP_NAME" --resource-group "$RESOURCE_GROUP" --query "properties.configuration.ingress.fqdn" -o tsv)
BACKEND_URL="https://${BACKEND_FQDN}"

echo ""
echo "=== Backend deployed (internal): $BACKEND_URL ==="

# --- Step 6b: Key Vault RBAC (conditional) ---
if [ "$USE_KEYVAULT" = "true" ]; then
  echo ""
  echo "=== Step 6b: Configure Managed Identity + Key Vault RBAC ==="

  # Enable system-assigned managed identity on the backend
  BACKEND_PRINCIPAL_ID=$(az containerapp identity assign \
    --name "$BACKEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --system-assigned \
    --query principalId -o tsv)
  echo "Backend Managed Identity: $BACKEND_PRINCIPAL_ID"

  # Get Key Vault resource ID
  KEYVAULT_RESOURCE_ID=$(az keyvault show \
    --name "$KEYVAULT_NAME" \
    --query id -o tsv)

  # Assign Key Vault Secrets User role
  az role assignment create \
    --role "Key Vault Secrets User" \
    --assignee "$BACKEND_PRINCIPAL_ID" \
    --scope "$KEYVAULT_RESOURCE_ID" \
    || echo "Role assignment already exists"

  echo "=== Key Vault RBAC configured ==="
else
  echo "=== USE_KEYVAULT=false — skipping Managed Identity and Key Vault RBAC ==="
fi

echo ""
echo "=== Step 7: Deploy Frontend ==="
if az containerapp show --name "$FRONTEND_APP_NAME" --resource-group "$RESOURCE_GROUP" &>/dev/null; then
  echo "Frontend app exists, updating image..."
  az containerapp update \
    --name "$FRONTEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --image "${ACR_LOGIN_SERVER}/incident-swarm-frontend:latest"
else
  az containerapp create \
    --name "$FRONTEND_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --environment "$ENVIRONMENT_NAME" \
    --image "${ACR_LOGIN_SERVER}/incident-swarm-frontend:latest" \
    --registry-server "$ACR_LOGIN_SERVER" \
    --registry-username "$ACR_NAME" \
    --registry-password "$ACR_PASSWORD" \
    --target-port 8501 \
    --ingress external \
    --min-replicas 1 \
    --max-replicas 1 \
    --cpu 0.5 \
    --memory 1.0Gi \
    --env-vars \
      BACKEND_URL="$BACKEND_URL"
fi

FRONTEND_FQDN=$(az containerapp show --name "$FRONTEND_APP_NAME" --resource-group "$RESOURCE_GROUP" --query "properties.configuration.ingress.fqdn" -o tsv)

echo ""
echo "============================================"
echo "  DEPLOYMENT COMPLETE"
echo "============================================"
echo "  Frontend: https://${FRONTEND_FQDN}  (public)"
echo "  Backend:  $BACKEND_URL  (internal only)"
echo ""
echo "  The backend is only reachable from within"
echo "  the Container Apps environment (by the frontend)."
echo "  Use the frontend URL to access the application."
echo "============================================"

read -p "Press Enter to close..."
