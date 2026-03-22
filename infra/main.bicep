targetScope = 'subscription'

// ---------------------------------------------------------------------------
// Parameters
// ---------------------------------------------------------------------------

@minLength(1)
@maxLength(64)
@description('Name of the environment (e.g. dev, staging, prod). Used to generate unique resource names.')
param environmentName string

@description('Primary Azure region for all resources.')
param location string

@description('Principal ID of the deployer, used for role assignments.')
param principalId string

@description('Azure region for OpenAI resources. Some regions have limited model quota.')
param openAiLocation string = 'swedencentral'

// ---------------------------------------------------------------------------
// Variables
// ---------------------------------------------------------------------------

var abbrs = loadJsonContent('./abbreviations.json')
var tags  = { 'azd-env-name': environmentName }

// Generate a unique suffix from the subscription and environment name
var resourceToken = uniqueString(subscription().subscriptionId, environmentName, location)

// Resource names following abbreviation conventions
var resourceGroupName     = '${abbrs.resourceGroup}-${environmentName}'
var openAiName            = '${abbrs.cognitiveAccount}-sc-${resourceToken}'
var searchName            = '${abbrs.searchService}-${resourceToken}'
var storageAccountName    = '${abbrs.storageAccount}${resourceToken}'
var appServicePlanName    = '${abbrs.appServicePlan}-${resourceToken}'
var webAppName            = '${abbrs.webApp}-${resourceToken}'
var functionAppName       = '${abbrs.functionApp}-${resourceToken}'
var appInsightsName       = '${abbrs.appInsights}-${resourceToken}'
var logAnalyticsName      = '${abbrs.logAnalyticsWorkspace}-${resourceToken}'
var keyVaultName          = '${abbrs.keyVault}-${resourceToken}'

// Application constants
var openAiDeploymentName  = 'gpt-4o-mini'
var openAiApiVersion      = '2024-10-21'
var searchIndexName       = 'runbooks'
var storageContainerName  = 'runbooks'

// ---------------------------------------------------------------------------
// Resource Group
// ---------------------------------------------------------------------------

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
  tags: tags
}

// ---------------------------------------------------------------------------
// Modules
// ---------------------------------------------------------------------------

module appInsights './modules/appinsights.bicep' = {
  name: 'appInsights'
  scope: rg
  params: {
    name: appInsightsName
    logAnalyticsWorkspaceName: logAnalyticsName
    location: location
    tags: tags
  }
}

module openAi './modules/openai.bicep' = {
  name: 'openAi'
  scope: rg
  params: {
    name: openAiName
    location: openAiLocation
    tags: tags
  }
}

module search './modules/search.bicep' = {
  name: 'search'
  scope: rg
  params: {
    name: searchName
    location: location
    tags: tags
  }
}

module storage './modules/storage.bicep' = {
  name: 'storage'
  scope: rg
  params: {
    name: storageAccountName
    location: location
    tags: tags
  }
}

module keyVault './modules/keyvault.bicep' = {
  name: 'keyVault'
  scope: rg
  params: {
    name: keyVaultName
    location: location
    tags: tags
    principalId: principalId
  }
}

module webApp './modules/webapp.bicep' = {
  name: 'webApp'
  scope: rg
  params: {
    name: webAppName
    appServicePlanName: appServicePlanName
    location: location
    tags: union(tags, { 'azd-service-name': 'web' })
    appSettings: {
      AZURE_OPENAI_ENDPOINT: openAi.outputs.endpoint
      AZURE_OPENAI_DEPLOYMENT: openAiDeploymentName
      AZURE_OPENAI_API_VERSION: openAiApiVersion
      AZURE_SEARCH_ENDPOINT: search.outputs.endpoint
      AZURE_SEARCH_INDEX_NAME: searchIndexName
      AZURE_SEARCH_ADMIN_KEY: search.outputs.adminKey
      AZURE_STORAGE_ACCOUNT_NAME: storage.outputs.name
      AZURE_STORAGE_CONTAINER_NAME: storageContainerName
      APPLICATIONINSIGHTS_CONNECTION_STRING: appInsights.outputs.connectionString
    }
  }
}

module functionApp './modules/function.bicep' = {
  name: 'functionApp'
  scope: rg
  params: {
    name: functionAppName
    location: location
    tags: union(tags, { 'azd-service-name': 'api' })
    appServicePlanId: webApp.outputs.appServicePlanId
    storageAccountName: storage.outputs.name
    storageAccountKey: storage.outputs.accountKey
    appSettings: {
      AZURE_OPENAI_ENDPOINT: openAi.outputs.endpoint
      AZURE_OPENAI_DEPLOYMENT: openAiDeploymentName
      AZURE_OPENAI_API_VERSION: openAiApiVersion
      AZURE_SEARCH_ENDPOINT: search.outputs.endpoint
      AZURE_SEARCH_INDEX_NAME: searchIndexName
      AZURE_SEARCH_ADMIN_KEY: search.outputs.adminKey
      AZURE_STORAGE_ACCOUNT_NAME: storage.outputs.name
      AZURE_STORAGE_CONTAINER_NAME: storageContainerName
      APPLICATIONINSIGHTS_CONNECTION_STRING: appInsights.outputs.connectionString
    }
  }
}

module roles './modules/roles.bicep' = {
  name: 'roles'
  scope: rg
  params: {
    openAiAccountName: openAi.outputs.name
    searchServiceName: search.outputs.name
    storageAccountName: storage.outputs.name
    webAppPrincipalId: webApp.outputs.principalId
    functionAppPrincipalId: functionApp.outputs.principalId
    currentUserPrincipalId: principalId
  }
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------

output AZURE_RESOURCE_GROUP string = rg.name
output AZURE_WEB_APP_URL string = 'https://${webApp.outputs.hostname}'
output AZURE_FUNCTION_APP_URL string = 'https://${functionApp.outputs.hostname}'
output AZURE_OPENAI_ENDPOINT string = openAi.outputs.endpoint
output AZURE_SEARCH_ENDPOINT string = search.outputs.endpoint
output AZURE_STORAGE_ACCOUNT_NAME string = storage.outputs.name
output AZURE_KEY_VAULT_NAME string = keyVault.outputs.name
