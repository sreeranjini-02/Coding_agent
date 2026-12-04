import re

from rapidfuzz import fuzz, process


# Standard answers that need no model call.
# Keys are lowercase questions with punctuation removed.
LOCAL_ANSWERS = {
    "what is a python list": (
        "A list is an ordered, changeable collection in Python, written with "
        "square brackets, for example `items = [1, 2, 3]`. You can add, remove, "
        "and change items."
    ),
    "what is a python dictionary": (
        "A dictionary stores key-value pairs in curly brackets, for example "
        "`user = {'name': 'Aarav', 'age': 21}`. You read a value with its key: "
        "`user['name']`."
    ),
    "what is a python tuple": (
        "A tuple is an ordered collection written with round brackets, for example "
        "`point = (3, 4)`. Unlike a list, it cannot be changed after it is created."
    ),
    "what is a python set": (
        "A set is an unordered collection of unique items, written with curly "
        "brackets, for example `tags = {'python', 'code'}`. Duplicates are removed "
        "automatically."
    ),
    "what is a function in python": (
        "A function is a named block of code that you can call again and again. "
        "It is defined with `def`, for example `def add(a, b): return a + b`."
    ),
    "what is a class in python": (
        "A class is a blueprint for objects. It groups data and functions together. "
        "Each object made from a class is called an instance."
    ),
    "what does self mean in python": (
        "`self` refers to the object that a method is being called on. It lets a "
        "method read and change that object's own data, such as `self.name`."
    ),
    "what is a for loop": (
        "A `for` loop repeats code once for each item in a sequence, for example "
        "`for n in [1, 2, 3]: print(n)`."
    ),
    "what is a while loop": (
        "A `while` loop repeats code as long as its condition stays true, for example "
        "`while count < 5: count += 1`. Make sure the condition eventually becomes false."
    ),
    "what is an api": (
        "An API (Application Programming Interface) is a set of rules that lets one "
        "program request data or actions from another program, usually over HTTP."
    ),
    "what is json": (
        "JSON (JavaScript Object Notation) is a text format for storing and sending "
        "structured data, using keys and values in curly brackets and square brackets."
    ),
    "what is git": (
        "Git is a version control tool. It records changes to your files over time, "
        "so you can review history, undo changes, and work with others."
    ),
    "what is sql": (
        "SQL (Structured Query Language) is the language used to read and change data "
        "in relational databases such as MySQL, using commands like SELECT, INSERT, "
        "UPDATE, and DELETE."
    ),
    "what is a primary key": (
        "A primary key is a column, or set of columns, that uniquely identifies each "
        "row in a table. It cannot be empty or repeated."
    ),
    "what is a foreign key": (
        "A foreign key is a column that links to the primary key of another table, "
        "so related rows stay consistent."
    ),
    "what is a rest api": (
        "A REST API is an API that uses standard HTTP methods such as GET, POST, PUT, "
        "and DELETE to work with resources identified by URLs."
    ),
}

# How similar a question must be to a stored one (0 to 100).
# 90 is strict enough that "what is a python list" will not match
# "what is a python dictionary".
SIMILARITY_CUTOFF = 90


def normalize(text):
    """Lowercases the text and removes punctuation, so small wording differences match."""
    lowered = (text or "").lower()
    lowered = re.sub(r"[^a-z ]", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def find_local_answer(question):
    """
    Returns a stored answer for a common question, or None.
    Tries an exact match first, then a close match with rapidfuzz.
    Anything else goes to the model.
    """
    key = normalize(question)

    if not key or len(key) > 80:
        return None

    # Exact match: fastest path
    if key in LOCAL_ANSWERS:
        return LOCAL_ANSWERS[key]

    # Close match: tolerates small typos and word changes
    result = process.extractOne(
        key,
        LOCAL_ANSWERS.keys(),
        scorer=fuzz.ratio,
        score_cutoff=SIMILARITY_CUTOFF,
    )

    if result is None:
        return None

    matched_key, score, _ = result
    return LOCAL_ANSWERS[matched_key]