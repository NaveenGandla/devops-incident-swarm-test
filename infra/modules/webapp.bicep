@description('Name of the web app.')
param name string

@description('Azure region for the resource.')
param location string

@description('Tags to apply to the resource.')
param tags object = {}

@description('Name of the App Service Plan.')
param appServicePlanName string

@description('Application settings for the web app.')
param appSettings object = {}

var planTags = reduce(
  map(filter(objectKeys(tags), key => key != 'azd-service-name'), key => { '${key}': tags[key] }),
  {},
  (cur, next) => union(cur, next)
)

resource appServicePlan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: appServicePlanName
  location: location
  tags: planTags
  kind: 'linux'
  sku: {
    name: 'B1'
  }
  properties: {
    reserved: true
  }
}

var appSettingsArray = [for item in objectKeys(appSettings): {
  name: item
  value: appSettings[item]
}]

resource webApp 'Microsoft.Web/sites@2023-12-01' = {
  name: name
  location: location
  tags: tags
  kind: 'app,linux'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: appServicePlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      appCommandLine: 'python -m streamlit run app.py --server.port 8000 --server.address 0.0.0.0'
      ftpsState: 'Disabled'
      appSettings: concat(appSettingsArray, [
        {
          name: 'SCM_DO_BUILD_DURING_DEPLOYMENT'
          value: 'true'
        }
        {
          name: 'ENABLE_ORYX_BUILD'
          value: 'true'
        }
      ])
    }
  }
}

@description('Resource ID of the web app.')
output id string = webApp.id

@description('Name of the web app.')
output name string = webApp.name

@description('Default hostname of the web app.')
output hostname string = webApp.properties.defaultHostName

@description('Principal ID of the system-assigned managed identity.')
output principalId string = webApp.identity.principalId

@description('Resource ID of the App Service Plan.')
output appServicePlanId string = appServicePlan.id
