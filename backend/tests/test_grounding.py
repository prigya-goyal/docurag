from app.services.rag.grounding import NOT_FOUND_PHRASE, compute_grounding, extract_citations


def make_chunks(count, text="The hostel fee is 5000 rupees."):
    return [
        {
            "chunk_id": f"c{i}",
            "text": text,
            "metadata": {"document_id": f"d{i}", "filename": "f.pdf", "page_number": i * 10},
            "hybrid_score": 0.9,
        }
        for i in range(1, count + 1)
    ]


def test_citation_keeps_its_original_number():
    # Only 2 and 4 are cited, so list position and excerpt number differ.
    citations = extract_citations(make_chunks(5), "A [2]. B [4].")
    assert [(c["index"], c["page_number"]) for c in citations] == [(2, 20), (4, 40)]


def test_grouped_citations_are_understood():
    citations = extract_citations(make_chunks(5), "A [2, 3]. B [3, 4].")
    assert [c["index"] for c in citations] == [2, 3, 4]


def test_refusal_has_no_sources_and_low_label():
    chunks = make_chunks(3)
    assert extract_citations(chunks, NOT_FOUND_PHRASE) == []
    assert compute_grounding(chunks, NOT_FOUND_PHRASE)[0] == "LOW"


def test_supported_number_is_high():
    assert compute_grounding(make_chunks(2), "The fee is 5,000 rupees [1][2].")[0] == "HIGH"


def test_invented_number_is_low():
    label, _, reason = compute_grounding(make_chunks(2), "The fee is 99999 rupees [1][2].")
    assert label == "LOW"
    assert "99999" in reason


def test_list_numbering_is_not_treated_as_a_fact():
    answer = "1. The fee is 5000 [1].\n2. It is in rupees [2]."
    assert compute_grounding(make_chunks(2), answer)[0] == "HIGH"
