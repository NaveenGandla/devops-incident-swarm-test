@description('Name of the Azure AI Search service.')
param name string

@description('Azure region for the resource.')
param location string

@description('Tags to apply to the resource.')
param tags object = {}

resource searchService 'Microsoft.Search/searchServices@2024-06-01-preview' = {
  name: name
  location: location
  tags: tags
  sku: {
    name: 'free'
  }
  properties: {
    replicaCount: 1
    partitionCount: 1
    hostingMode: 'default'
    semanticSearch: 'free'
    publicNetworkAccess: 'enabled'
  }
}

@description('Resource ID of the search service.')
output id string = searchService.id

@description('Name of the search service.')
output name string = searchService.name

@description('Endpoint of the search service.')
output endpoint string = 'https://${searchService.name}.search.windows.net'

@description('Primary admin key for the search service.')
#disable-next-line outputs-should-not-contain-secrets
output adminKey string = searchService.listAdminKeys().primaryKey
