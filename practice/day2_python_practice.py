"""
Day 2 Python practice: common Data Engineer interview questions.

Fill in each function, then run:  python practice/day2_python_practice.py
Every check must print PASS. Don't use pandas unless the question says so.
"""


# 1. Count duplicates with a dict (no Counter, no pandas)
#    find_duplicates(["a", "b", "a", "c", "b", "a"]) -> {"a": 3, "b": 2}
def find_duplicates(items: list) -> dict:
    ...


# 2. Flatten nested JSON: nested keys joined with "_"
#    {"id": 1, "customer": {"city": "SP", "geo": {"lat": -23.5}}}
#    -> {"id": 1, "customer_city": "SP", "customer_geo_lat": -23.5}
def flatten(record: dict, parent: str = "") -> dict:
    ...


# 3. Read a large file in chunks without loading it all into memory.
#    Return the number of lines that contain the word "delivered".
#    Hint: iterate over the file object line by line, or read fixed-size blocks.
def count_delivered(path: str) -> int:
    ...


# 4. Keep the latest record per key (the Python version of ROW_NUMBER() = 1)
#    rows = [{"id": 1, "ts": 5}, {"id": 1, "ts": 9}, {"id": 2, "ts": 3}]
#    -> [{"id": 1, "ts": 9}, {"id": 2, "ts": 3}]   (sorted by id)
def latest_per_key(rows: list[dict]) -> list[dict]:
    ...


# 5. Write a retry decorator: retry a function up to n times on any exception,
#    then raise the last exception. (This is what api_extract.py does inline.)
def retry(n: int):
    ...


# 6. Merge overlapping date ranges (a common scenario question)
#    [("2024-01-01","2024-01-05"), ("2024-01-04","2024-01-10"), ("2024-02-01","2024-02-02")]
#    -> [("2024-01-01","2024-01-10"), ("2024-02-01","2024-02-02")]
def merge_ranges(ranges: list[tuple[str, str]]) -> list[tuple[str, str]]:
    ...


# ---------------- checks: don't edit below ----------------
if __name__ == "__main__":
    import os
    import tempfile

    def check(name, got, expected):
        print(f"{'PASS' if got == expected else 'FAIL'}  {name}" + ("" if got == expected else f"\n      got {got!r}\n      expected {expected!r}"))

    check("1 find_duplicates", find_duplicates(["a", "b", "a", "c", "b", "a"]), {"a": 3, "b": 2})
    check("2 flatten", flatten({"id": 1, "customer": {"city": "SP", "geo": {"lat": -23.5}}}),
          {"id": 1, "customer_city": "SP", "customer_geo_lat": -23.5})

    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as f:
        f.write("o1,delivered\no2,shipped\no3,delivered\no4,canceled\n")
    check("3 count_delivered", count_delivered(f.name), 2)
    os.remove(f.name)

    check("4 latest_per_key", latest_per_key([{"id": 1, "ts": 5}, {"id": 1, "ts": 9}, {"id": 2, "ts": 3}]),
          [{"id": 1, "ts": 9}, {"id": 2, "ts": 3}])

    calls = {"n": 0}
    try:
        @retry(3)
        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise ValueError("boom")
            return "ok"
        check("5 retry", (flaky(), calls["n"]), ("ok", 3))
    except Exception as exc:
        print(f"FAIL  5 retry ({exc!r})")

    check("6 merge_ranges", merge_ranges([("2024-01-01", "2024-01-05"), ("2024-01-04", "2024-01-10"),
                                          ("2024-02-01", "2024-02-02")]),
          [("2024-01-01", "2024-01-10"), ("2024-02-01", "2024-02-02")])
