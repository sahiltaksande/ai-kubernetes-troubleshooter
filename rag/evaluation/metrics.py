from statistics import mean

from rag.evaluation.schemas import EvaluationCase

from rag.retrieval.schemas import RetrievedChunk


def evaluate_retrieval(
    case: EvaluationCase,
    chunks: list[RetrievedChunk],
    corpus_chunks,
    *,
    top_k: int,
):

    if type(top_k) is not int or top_k < 1:

        raise ValueError("Invalid evaluation Top-K.")

    ranked = chunks[:top_k]

    ids = [
        chunk.chunk_id
        for chunk in ranked
    ]

    if len(set(ids)) != len(ids):

        raise ValueError(
            "Duplicate chunks in ranked results."
        )

    expected_runbooks = set(
        case.expected_runbooks
    )

    expected_sections = set(
        case.expected_sections
    )

    if case.category == "out_of_domain":

        return {
            "case_id": case.id,
            "category": case.category,
            "returned_chunks": len(ranked),
            "correct_rejection": int(not ranked),
            "false_positive": int(bool(ranked)),
        }

    relevant_ids = {
        str(chunk.chunk_id)
        for chunk in corpus_chunks
        if chunk.metadata.id in expected_runbooks
    }

    if not relevant_ids:

        raise ValueError(
            "Expected relevant corpus chunks not found."
        )

    relevance = [
        chunk.chunk_id in relevant_ids
        for chunk in ranked
    ]

    relevant_count = sum(relevance)

    first_relevant_rank = next(
        (
            rank
            for rank, relevant in enumerate(
                relevance,
                start=1,
            )
            if relevant
        ),
        None,
    )

    retrieved_runbooks = {
        chunk.runbook_id
        for chunk, relevant in zip(ranked, relevance)
        if relevant
    }

    retrieved_sections = {
        chunk.section
        for chunk, relevant in zip(ranked, relevance)
        if relevant
    }

    matched_sections = (
        retrieved_sections & expected_sections
    )

    expected_pairs = {
        (runbook_id, section)
        for runbook_id in expected_runbooks
        for section in expected_sections
    }

    retrieved_pairs = {
        (chunk.runbook_id, chunk.section)
        for chunk, relevant in zip(ranked, relevance)
        if relevant
    }

    return {
        "case_id": case.id,
        "category": case.category,
        "returned_chunks": len(ranked),
        "relevant_chunks": relevant_count,
        "total_relevant_chunks": len(relevant_ids),

        "hit": int(relevant_count > 0),

        "top_1_accuracy": int(
            bool(relevance) and relevance[0]
        ),

        "precision_at_k": (
            relevant_count / top_k
        ),

        "recall_at_k": (
            relevant_count / len(relevant_ids)
        ),

        "reciprocal_rank": (
            1.0 / first_relevant_rank
            if first_relevant_rank
            else 0.0
        ),

        "runbook_coverage": (
            len(retrieved_runbooks & expected_runbooks)
            / len(expected_runbooks)
        ),

        "section_hit": int(
            bool(matched_sections)
        ),

        "section_coverage": (
            len(matched_sections)
            / len(expected_sections)
        ),

        "runbook_section_coverage": (
            len(retrieved_pairs & expected_pairs)
            / len(expected_pairs)
        ),
    }


def aggregate_metrics(results):

    if not results:

        raise ValueError(
            "Cannot aggregate empty evaluation results."
        )

    in_domain = [
        result
        for result in results
        if result["category"] != "out_of_domain"
    ]

    out_of_domain = [
        result
        for result in results
        if result["category"] == "out_of_domain"
    ]

    def average(records, key):

        if not records:

            return None

        return round(
            mean(record[key] for record in records),
            6,
        )

    return {
        "total_cases": len(results),

        "in_domain_cases": len(in_domain),

        "out_of_domain_cases": len(out_of_domain),

        "hit_rate": average(
            in_domain, "hit"
        ),

        "top_1_accuracy": average(
            in_domain, "top_1_accuracy"
        ),

        "mean_precision_at_k": average(
            in_domain, "precision_at_k"
        ),

        "mean_recall_at_k": average(
            in_domain, "recall_at_k"
        ),

        "mean_reciprocal_rank": average(
            in_domain, "reciprocal_rank"
        ),

        "mean_runbook_coverage": average(
            in_domain, "runbook_coverage"
        ),

        "section_hit_rate": average(
            in_domain, "section_hit"
        ),

        "mean_section_coverage": average(
            in_domain, "section_coverage"
        ),

        "mean_runbook_section_coverage": average(
            in_domain, "runbook_section_coverage"
        ),

        "out_of_domain_rejection_rate": average(
            out_of_domain, "correct_rejection"
        ),

        "out_of_domain_false_positive_rate": average(
            out_of_domain, "false_positive"
        ),
    }
