using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Azure.Cosmos;
using Microsoft.Extensions.Logging;
using RepairPlanner.Models;

namespace RepairPlanner.Services;

public sealed class CosmosDbService
{
    private readonly ILogger<CosmosDbService> _logger;
    private readonly Container _technicians;
    private readonly Container _partsInventory;
    private readonly Container _workOrders;

    public CosmosDbService(
        CosmosClient cosmosClient,
        string databaseName,
        ILogger<CosmosDbService> logger,
        string techniciansContainerName = "Technicians",
        string partsInventoryContainerName = "PartsInventory",
        string workOrdersContainerName = "WorkOrders")
    {
        _logger = logger;
        _technicians = cosmosClient.GetContainer(databaseName, techniciansContainerName);
        _partsInventory = cosmosClient.GetContainer(databaseName, partsInventoryContainerName);
        _workOrders = cosmosClient.GetContainer(databaseName, workOrdersContainerName);
    }

    public async Task<IReadOnlyList<Technician>> QueryAvailableTechniciansBySkillsAsync(
        IEnumerable<string> requiredSkills, CancellationToken cancellationToken = default)
    {
        var skills = requiredSkills.Where(s => !string.IsNullOrWhiteSpace(s))
            .Select(s => s.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();

        var query = new QueryDefinition("SELECT * FROM c WHERE c.available = true");
        var results = new List<Technician>();

        try
        {
            using FeedIterator<Technician> iterator = _technicians.GetItemQueryIterator<Technician>(query);
            while (iterator.HasMoreResults)
            {
                FeedResponse<Technician> page = await iterator.ReadNextAsync(cancellationToken);
                results.AddRange(page);
            }

            if (skills.Length == 0)
            {
                _logger.LogInformation("Found {Count} available technicians", results.Count);
                return results;
            }

            // Rank by skill overlap
            var ranked = results
                .Select(t => new { Technician = t, MatchCount = t.Skills.Count(s => skills.Contains(s, StringComparer.OrdinalIgnoreCase)) })
                .Where(x => x.MatchCount > 0)
                .OrderByDescending(x => x.MatchCount)
                .Select(x => x.Technician)
                .ToList();

            _logger.LogInformation("Found {Count} available technicians matching skills", ranked.Count);
            return ranked;
        }
        catch (CosmosException ex) when (ex.StatusCode == HttpStatusCode.NotFound)
        {
            _logger.LogWarning("Technicians container not found");
            return Array.Empty<Technician>();
        }
    }

    public async Task<IReadOnlyList<Part>> GetPartsByPartNumbersAsync(
        IEnumerable<string> partNumbers, CancellationToken cancellationToken = default)
    {
        var numbers = partNumbers.Where(pn => !string.IsNullOrWhiteSpace(pn))
            .Select(pn => pn.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();

        if (numbers.Length == 0) return Array.Empty<Part>();

        var query = new QueryDefinition("SELECT * FROM c WHERE ARRAY_CONTAINS(@partNumbers, c.partNumber)")
            .WithParameter("@partNumbers", numbers);

        var results = new List<Part>();

        try
        {
            using FeedIterator<Part> iterator = _partsInventory.GetItemQueryIterator<Part>(query);
            while (iterator.HasMoreResults)
            {
                FeedResponse<Part> page = await iterator.ReadNextAsync(cancellationToken);
                results.AddRange(page);
            }

            _logger.LogInformation("Fetched {Count} parts", results.Count);
            return results;
        }
        catch (CosmosException ex) when (ex.StatusCode == HttpStatusCode.NotFound)
        {
            _logger.LogWarning("Parts container not found");
            return Array.Empty<Part>();
        }
    }

    public async Task<WorkOrder> CreateWorkOrderAsync(WorkOrder workOrder, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(workOrder.Id))
            workOrder.Id = $"wo-{Guid.NewGuid():N}";

        if (string.IsNullOrWhiteSpace(workOrder.WorkOrderNumber))
            workOrder.WorkOrderNumber = $"WO-{DateTimeOffset.UtcNow:yyyyMMdd}-{Random.Shared.Next(1, 999):D3}";

        if (string.IsNullOrWhiteSpace(workOrder.Status))
            workOrder.Status = "new";

        try
        {
            ItemResponse<WorkOrder> response = await _workOrders.CreateItemAsync(
                workOrder, partitionKey: new PartitionKey(workOrder.Status), cancellationToken: cancellationToken);

            _logger.LogInformation("Created work order {WO} (id={Id}, status={Status})",
                response.Resource.WorkOrderNumber, response.Resource.Id, response.Resource.Status);

            return response.Resource;
        }
        catch (CosmosException ex) when (ex.StatusCode == HttpStatusCode.Conflict)
        {
            _logger.LogWarning("Work order id conflict for id={Id}", workOrder.Id);
            throw;
        }
    }
}
