"""
CreditSetu Transaction Graph Schemas – Phase 5
===============================================
Pydantic schemas representing graph-derived financial behavioral feature sets.
"""

from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class GraphNodeSchema(BaseModel):
    node_id: str
    node_type: str  # USER or COUNTERPARTY
    label: str


class GraphEdgeSchema(BaseModel):
    source: str
    target: str
    transaction_count: int
    total_amount: float
    first_transaction_date: str
    last_transaction_date: str


class GraphMetadataSchema(BaseModel):
    transaction_count: int
    node_count: int
    edge_count: int
    unspecified_counterparty_count: int
    sufficient_history: bool


class CounterpartyFeaturesSchema(BaseModel):
    unique_counterparty_count: int
    incoming_counterparty_count: int
    outgoing_counterparty_count: int
    bi_directional_counterparty_count: int


class TransactionRelationshipFeaturesSchema(BaseModel):
    total_graph_transaction_count: int
    total_graph_amount: float
    total_incoming_amount: float
    total_outgoing_amount: float
    max_single_counterparty_volume: float


class DegreeFeaturesSchema(BaseModel):
    incoming_degree: int
    outgoing_degree: int
    raw_total_degree: int
    normalized_degree_centrality: float


class GraphFeatureSetResponseSchema(BaseModel):
    graph_version: str
    user_id: str
    as_of_date: str
    window_days: int
    graph_metadata: GraphMetadataSchema
    counterparty_features: CounterpartyFeaturesSchema
    transaction_relationship_features: TransactionRelationshipFeaturesSchema
    degree_features: DegreeFeaturesSchema
    nodes: List[GraphNodeSchema]
    edges: List[GraphEdgeSchema]

    model_config = ConfigDict(from_attributes=True)
