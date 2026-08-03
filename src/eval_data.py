"""
A small hand labeled evaluation set.

Each entry is a natural language query paired with the document numbers of the
patents that truly answer it. The queries are written on purpose to use
different words than the target patents, for example "runs without air" instead
of "non-pneumatic". That is exactly the case where keyword search struggles and
semantic search should do better, so this set is a fair way to compare the two.

This is the same idea as a retrieval eval harness you would build when tuning a
real search system: fixed queries, known correct answers, and a metric that
tells you which engine ranks the right answers higher.
"""

EVAL_SET = [
    {
        "query": "reducing road noise inside the cabin",
        "relevant": {"20240059105"},  # discrete sound absorbers for tire cavity noise
    },
    {
        "query": "a tire that runs without any air",
        "relevant": {"20240100881", "20240100883", "20240075771", "20240092123"},  # airless and non pneumatic tires
    },
    {
        "query": "attaching a trailer to a truck",
        "relevant": {"20240075776", "20240075775"},  # hitch receiver, trailer tongue system
    },
    {
        "query": "machine for swapping vehicle tires",
        "relevant": {"20240075773", "20240075774"},  # tyre changing machine
    },
    {
        "query": "sensing tire pressure electronically",
        "relevant": {"20240092127", "20240083200", "20240083203"},  # pressure sensing, tyre monitor, tire inflation
    },
    {
        "query": "spare wheel used in an emergency",
        "relevant": {"20240059099", "20240051335"},  # emergency trailer wheel, expandable spare wheel
    },
]
