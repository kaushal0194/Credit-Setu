"""
CreditSetu Transaction Graph Construction Engine – Phase 5
===========================================================
Deterministic, explainable transaction graph construction and metric extraction engine.

Graph Version: 1.0

Engineering Decisions:
  1. Primary User Node: `USER_<user_id>` (Ego node).
  2. Counterparty Nodes: `CP_<NORMALIZED_KEY>` derived deterministically from transaction descriptions.
  3. Fallback Policy: Missing/empty descriptions map to `CP_UNSPECIFIED_COUNTERPARTY` with metadata tracking.
  4. Directed Edges:
     - CREDIT (Inflow): `CP_<key>` -> `USER_<user_id>`
     - DEBIT (Outflow): `USER_<user_id>` -> `CP_<key>`
  5. Monetary Aggregations: Computed using `Decimal` fixed-precision arithmetic, formatted as floats for JSON serialization.
  6. Data Leakage Prevention: Evaluates transactions only up to `as_of_date` cutoff within a 90-day window.
  7. Storage Architecture: Computed dynamically on-demand from Phase 3 stored transactions (SQLite remains source of truth).
"""

import re
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Set, Tuple

GRAPH_VERSION = "1.0"


def parse_cutoff_date(as_of_date_str: Optional[str]) -> datetime:
    """Parses optional as_of_date string or returns current UTC time (timezone naive)."""
    if not as_of_date_str:
        return datetime.utcnow()

    cleaned = as_of_date_str.strip()
    date_formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ]
    res = None
    for fmt in date_formats:
        try:
            res = datetime.strptime(cleaned, fmt)
            break
        except ValueError:
            continue

    if res is None:
        try:
            res = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        except ValueError:
            res = datetime.utcnow()

    if res.tzinfo is not None:
        res = res.replace(tzinfo=None)

    return res


def normalize_counterparty_key(description: Optional[str]) -> Tuple[str, bool]:
    """
    Deterministically normalizes raw transaction description into a counterparty key.
    Returns tuple: (counterparty_key, is_unspecified_flag)
    """
    if not description or not description.strip():
        return ("CP_UNSPECIFIED_COUNTERPARTY", True)

    text = description.strip().upper()

    # Remove common transaction prefix noise patterns deterministically
    prefixes_to_strip = [
        r"^MOCK\s+AA:\s*",
        r"^UPI\s+RECEIVED\s+FROM\s*",
        r"^UPI\s+PAYOUT\s+TO\s*",
        r"^UPI\s+PAYMENT\s+TO\s*",
        r"^UPI\s+MERCHANT\s*",
        r"^PAYMENT\s+TO\s*",
        r"^PAYMENT\s+FROM\s*",
        r"^RECEIVED\s+FROM\s*",
        r"^TRANSFER\s+TO\s*",
        r"^TRANSFER\s+FROM\s*",
        r"^CREDIT\s+FROM\s*",
        r"^DEBIT\s+TO\s*",
        r"^DEPOSIT\s+FROM\s*",
    ]
    for pattern in prefixes_to_strip:
        text = re.sub(pattern, "", text)

    # Clean special characters except alphanumerics and space
    clean_text = re.sub(r"[^A-Z0-9\s_]", "", text)
    clean_text = re.sub(r"\s+", "_", clean_text.strip())

    if not clean_text:
        return ("CP_UNSPECIFIED_COUNTERPARTY", True)

    return (f"CP_{clean_text}", False)


def extract_transaction_graph(
    db,
    user_id: str,
    as_of_date_str: Optional[str] = None,
    window_days: int = 90,
) -> Dict:
    """
    Main Transaction Graph Construction Engine.
    Queries stored transactions for `user_id` up to `as_of_date` cutoff in 90-day window,
    builds directed counterparty graph, computes deterministic graph metrics, and returns structured payload.
    """
    cutoff_date = parse_cutoff_date(as_of_date_str)
    window_start = cutoff_date - timedelta(days=window_days)

    # 1. Fetch strictly user's transactions up to cutoff_date within window
    if not hasattr(db, "list_user_transactions"):
        from repositories.sqlite_repo import SQLiteRepository

        db = SQLiteRepository(db)

    tx_query = db.list_user_transactions(
        user_id=user_id,
        start_date=window_start,
        end_date=cutoff_date,
        ascending=True,
    )

    total_tx_count = len(tx_query)
    user_node_id = f"USER_{user_id}"

    # Handle Empty History safely
    if total_tx_count == 0:
        return {
            "graph_version": GRAPH_VERSION,
            "user_id": user_id,
            "as_of_date": cutoff_date.isoformat(),
            "window_days": window_days,
            "graph_metadata": {
                "transaction_count": 0,
                "node_count": 1,  # User node only
                "edge_count": 0,
                "unspecified_counterparty_count": 0,
                "sufficient_history": False,
            },
            "counterparty_features": {
                "unique_counterparty_count": 0,
                "incoming_counterparty_count": 0,
                "outgoing_counterparty_count": 0,
                "bi_directional_counterparty_count": 0,
            },
            "transaction_relationship_features": {
                "total_graph_transaction_count": 0,
                "total_graph_amount": 0.0,
                "total_incoming_amount": 0.0,
                "total_outgoing_amount": 0.0,
                "max_single_counterparty_volume": 0.0,
            },
            "degree_features": {
                "incoming_degree": 0,
                "outgoing_degree": 0,
                "raw_total_degree": 0,
                "normalized_degree_centrality": 0.0,
            },
            "nodes": [
                {"node_id": user_node_id, "node_type": "USER", "label": f"User {user_id}"}
            ],
            "edges": [],
        }

    # 2. Process transactions into nodes and directed edges
    nodes_set: Set[str] = {user_node_id}
    counterparty_info: Dict[str, Dict] = {}  # cp_key -> info dict
    edge_map: Dict[Tuple[str, str], Dict] = {}  # (source, target) -> edge_data

    incoming_cps: Set[str] = set()
    outgoing_cps: Set[str] = set()
    unspecified_count = 0

    total_graph_amount_dec = Decimal("0.00")
    total_incoming_amount_dec = Decimal("0.00")
    total_outgoing_amount_dec = Decimal("0.00")

    for tx in tx_query:
        tx_amt = Decimal(str(tx.amount)) if not isinstance(tx.amount, Decimal) else tx.amount
        total_graph_amount_dec += tx_amt

        cp_key, is_unspec = normalize_counterparty_key(tx.description)
        if is_unspec:
            unspecified_count += 1

        nodes_set.add(cp_key)

        if cp_key not in counterparty_info:
            counterparty_info[cp_key] = {
                "key": cp_key,
                "is_unspecified": is_unspec,
                "credit_count": 0,
                "debit_count": 0,
                "total_credit_dec": Decimal("0.00"),
                "total_debit_dec": Decimal("0.00"),
            }

        if tx.transaction_type == "CREDIT":
            # Flow: Counterparty -> User
            source_node = cp_key
            target_node = user_node_id
            incoming_cps.add(cp_key)
            total_incoming_amount_dec += tx_amt

            cp_info = counterparty_info[cp_key]
            cp_info["credit_count"] += 1
            cp_info["total_credit_dec"] += tx_amt
        else:
            # DEBIT Flow: User -> Counterparty
            source_node = user_node_id
            target_node = cp_key
            outgoing_cps.add(cp_key)
            total_outgoing_amount_dec += tx_amt

            cp_info = counterparty_info[cp_key]
            cp_info["debit_count"] += 1
            cp_info["total_debit_dec"] += tx_amt

        edge_key = (source_node, target_node)
        if edge_key not in edge_map:
            edge_map[edge_key] = {
                "source": source_node,
                "target": target_node,
                "transaction_count": 0,
                "total_amount_dec": Decimal("0.00"),
                "first_date": tx.transaction_date,
                "last_date": tx.transaction_date,
            }

        e = edge_map[edge_key]
        e["transaction_count"] += 1
        e["total_amount_dec"] += tx_amt
        if tx.transaction_date < e["first_date"]:
            e["first_date"] = tx.transaction_date
        if tx.transaction_date > e["last_date"]:
            e["last_date"] = tx.transaction_date

    # 3. Calculate Counterparty & Degree Metrics
    unique_counterparties = set(counterparty_info.keys())
    unique_cp_count = len(unique_counterparties)
    incoming_cp_count = len(incoming_cps)
    outgoing_cp_count = len(outgoing_cps)
    bi_directional_cp_count = len(incoming_cps.intersection(outgoing_cps))

    node_count = len(nodes_set)
    edge_count = len(edge_map)

    incoming_degree = incoming_cp_count
    outgoing_degree = outgoing_cp_count
    raw_total_degree = incoming_degree + outgoing_degree

    # Normalized Degree Centrality formula:
    # C_D(v) = deg(v) / (N - 1) where N is total node count.
    # For ego user node with N nodes in graph (1 User + K Counterparties): N - 1 = K.
    # Ratio = K / K = 1.0 if K > 0 else 0.0.
    normalized_degree_centrality = (
        round(float(unique_cp_count) / float(node_count - 1), 4)
        if (node_count > 1 and unique_cp_count > 0)
        else 0.0
    )

    # Max single counterparty total transaction volume
    max_cp_vol_dec = Decimal("0.00")
    for cp_info in counterparty_info.values():
        cp_tot = cp_info["total_credit_dec"] + cp_info["total_debit_dec"]
        if cp_tot > max_cp_vol_dec:
            max_cp_vol_dec = cp_tot

    # Construct serialized nodes list (sorted for determinism)
    nodes_list = [
        {
            "node_id": user_node_id,
            "node_type": "USER",
            "label": f"Authenticated User ({user_id})",
        }
    ]
    for cp_k in sorted(list(unique_counterparties)):
        label = "Unspecified Counterparty" if cp_k == "CP_UNSPECIFIED_COUNTERPARTY" else cp_k.replace("CP_", "").replace("_", " ")
        nodes_list.append({
            "node_id": cp_k,
            "node_type": "COUNTERPARTY",
            "label": label,
        })

    # Construct serialized edges list (sorted by source, target for determinism)
    edges_list = []
    for (src, tgt) in sorted(list(edge_map.keys())):
        e = edge_map[(src, tgt)]
        edges_list.append({
            "source": e["source"],
            "target": e["target"],
            "transaction_count": e["transaction_count"],
            "total_amount": float(e["total_amount_dec"]),
            "first_transaction_date": e["first_date"].isoformat(),
            "last_transaction_date": e["last_date"].isoformat(),
        })

    return {
        "graph_version": GRAPH_VERSION,
        "user_id": user_id,
        "as_of_date": cutoff_date.isoformat(),
        "window_days": window_days,
        "graph_metadata": {
            "transaction_count": total_tx_count,
            "node_count": node_count,
            "edge_count": edge_count,
            "unspecified_counterparty_count": unspecified_count,
            "sufficient_history": total_tx_count >= 3,
        },
        "counterparty_features": {
            "unique_counterparty_count": unique_cp_count,
            "incoming_counterparty_count": incoming_cp_count,
            "outgoing_counterparty_count": outgoing_cp_count,
            "bi_directional_counterparty_count": bi_directional_cp_count,
        },
        "transaction_relationship_features": {
            "total_graph_transaction_count": total_tx_count,
            "total_graph_amount": float(total_graph_amount_dec),
            "total_incoming_amount": float(total_incoming_amount_dec),
            "total_outgoing_amount": float(total_outgoing_amount_dec),
            "max_single_counterparty_volume": float(max_cp_vol_dec),
        },
        "degree_features": {
            "incoming_degree": incoming_degree,
            "outgoing_degree": outgoing_degree,
            "raw_total_degree": raw_total_degree,
            "normalized_degree_centrality": normalized_degree_centrality,
        },
        "nodes": nodes_list,
        "edges": edges_list,
    }
