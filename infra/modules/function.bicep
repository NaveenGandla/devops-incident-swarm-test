@description('Name of the function app.')
param name string

@description('Azure region for the resource.')
param location string

@description('Tags to apply to the resource.')
param tags object = {}

@description('Name of the storage account used by the function app.')
param storageAccountName string

@secure()
@description('Access key for the storage account.')
param storageAccountKey string

@description('Additional application settings for the function app.')
param appSettings object = {}

@description('Resource ID of the App Service Plan to host this function on.')
param appServicePlanId string

var baseSettings = [
  {
    name: 'AzureWebJobsStorage'
    value: 'DefaultEndpointsProtocol=https;AccountName=${storageAccountName};AccountKey=${storageAccountKey};EndpointSuffix=core.windows.net'
  }
  {
    name: 'FUNCTIONS_EXTENSION_VERSION'
    value: '~4'
  }
  {
    name: 'FUNCTIONS_WORKER_RUNTIME'
    value: 'python'
  }
  {
    name: 'AzureWebJobsFeatureFlags'
    value: 'EnableWorkerIndexing'
  }
  {
    name: 'SCM_DO_BUILD_DURING_DEPLOYMENT'
    value: 'true'
  }
  {
    name: 'ENABLE_ORYX_BUILD'
    value: 'true'
  }
]

var customSettings = [for item in objectKeys(appSettings): {
  name: item
  value: appSettings[item]
}]

resource functionApp 'Microsoft.Web/sites@2023-12-01' = {
  name: name
  location: location
  tags: tags
  kind: 'functionapp,linux'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: appServicePlanId
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      ftpsState: 'Disabled'
      appSettings: concat(baseSettings, customSettings)
    }
  }
}

@description('Resource ID of the function app.')
output id string = functionApp.id

@description('Name of the function app.')
output name string = functionApp.name

@description('Default hostname of the function app.')
output hostname string = functionApp.properties.defaultHostName

@description('Principal ID of the system-assigned managed identity.')
output principalId string = functionApp.identity.principalId
