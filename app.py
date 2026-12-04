import sqlite3
import streamlit as st

DB_NAME = "library.db"
DEMAND_SCORE = {"High": 3, "Medium": 2, "Low": 1}

def db():
    return sqlite3.connect(DB_NAME)

def create_database():
    conn = db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            author TEXT DEFAULT '',
            isbn TEXT DEFAULT '',
            category TEXT NOT NULL,
            demand TEXT NOT NULL,
            building TEXT DEFAULT '',
            floor INTEGER DEFAULT 1,
            room TEXT DEFAULT '',
            rack INTEGER DEFAULT 0,
            shelf INTEGER DEFAULT 1,
            position INTEGER DEFAULT 0,
            availability TEXT DEFAULT 'Available'
        )
    """)
    conn.commit()
    conn.close()

def get_books():
    conn = db()
    rows = conn.execute("""
        SELECT id,name,author,isbn,category,demand,building,floor,room,
               rack,shelf,position,availability
        FROM books ORDER BY id
    """).fetchall()
    conn.close()

    return [{
        "id": r[0], "name": r[1], "author": r[2], "isbn": r[3],
        "category": r[4], "demand": r[5], "building": r[6],
        "floor": r[7], "room": r[8], "rack": r[9], "shelf": r[10],
        "position": r[11], "availability": r[12],
        "priority": DEMAND_SCORE[r[5]]
    } for r in rows]

def add_book(name, author, isbn, category, demand):
    conn = db()
    conn.execute("""
        INSERT INTO books(name,author,isbn,category,demand)
        VALUES(?,?,?,?,?)
    """, (name, author, isbn, category, demand))
    conn.commit()
    conn.close()

def clear_books():
    conn = db()
    conn.execute("DELETE FROM books")
    conn.commit()
    conn.close()

def load_samples():
    samples = [
        ("Python Basics","John Smith","ISBN001","Programming","High"),
        ("Data Structures","Robert Lee","ISBN002","Programming","High"),
        ("DBMS","James Brown","ISBN003","Database","Medium"),
        ("SQL Fundamentals","Mary Wilson","ISBN004","Database","High"),
        ("Operating Systems","Andrew Clark","ISBN005","Programming","Low"),
        ("Machine Learning","David Miller","ISBN006","AI","High"),
        ("Artificial Intelligence","Alan Jones","ISBN007","AI","Medium"),
        ("Harry Potter","J K Rowling","ISBN008","Fiction","High"),
        ("The Alchemist","Paulo Coelho","ISBN009","Fiction","Medium"),
        ("C Programming","Dennis Ritchie","ISBN010","Programming","Medium")
    ]
    conn = db()
    conn.executemany("""
        INSERT INTO books(name,author,isbn,category,demand)
        VALUES(?,?,?,?,?)
    """, samples)
    conn.commit()
    conn.close()

def optimize(books, rack_count, capacity, building, floor, room):
    books = sorted(books, key=lambda b: b["priority"], reverse=True)

    racks = [{
        "rack": i,
        "shelf": 1,
        "books": [],
        "categories": set()
    } for i in range(1, rack_count + 1)]

    for book in books:
        best = None
        best_score = -1
        best_reasons = []

        for rack in racks:
            if len(rack["books"]) >= capacity:
                continue

            score = 0
            reasons = []

            if book["category"] in rack["categories"]:
                score += 10
                reasons.append("same category is already on this rack")
            elif not rack["books"]:
                score += 5
                reasons.append("this rack is empty")
            else:
                score += 1
                reasons.append("this rack has available space")

            if book["demand"] == "High":
                score += max(1, 4 - rack["rack"])
                if rack["rack"] == 1:
                    reasons.append("high-demand book gets the easiest-access rack")
                else:
                    reasons.append("high-demand book gets an available rack")
            elif book["demand"] == "Medium":
                score += 2
                reasons.append("medium borrowing demand")
            else:
                score += 1
                reasons.append("low borrowing demand")

            remaining = capacity - len(rack["books"])
            score += remaining * 0.1
            reasons.append(f"{remaining} position(s) were available")

            if score > best_score:
                best_score = score
                best = rack
                best_reasons = reasons

        if best is None:
            book["assigned"] = False
            book["reason"] = "No position is available because all racks are full."
            continue

        position = len(best["books"]) + 1
        best["books"].append(book)
        best["categories"].add(book["category"])

        book.update({
            "assigned": True,
            "building": building,
            "floor": floor,
            "room": room,
            "rack": best["rack"],
            "shelf": 1,
            "position": position,
            "score": round(best_score, 1)
        })

        book["location"] = (
            f"{building} → Floor {floor} → Room {room} → "
            f"Rack {best['rack']} → Shelf 1 → Position {position}"
        )
        book["reason"] = (
            f"Placed at {book['location']} because "
            + "; ".join(best_reasons) + "."
        )

    return racks

def save_locations(books):
    conn = db()
    for b in books:
        if b.get("assigned"):
            conn.execute("""
                UPDATE books
                SET building=?,floor=?,room=?,rack=?,shelf=?,position=?
                WHERE id=?
            """, (b["building"],b["floor"],b["room"],b["rack"],
                  b["shelf"],b["position"],b["id"]))
    conn.commit()
    conn.close()

st.set_page_config(page_title="LibOpt", page_icon="📚", layout="wide")
create_database()

st.title("📚 LibOpt")
st.subheader("Intelligent Library Book Arrangement & Location Optimizer")
st.write("Arrange books intelligently and find their exact physical location.")

st.sidebar.header("⚙️ Library Settings")
rack_count = st.sidebar.number_input("Number of racks", 1, 50, 3)
capacity = st.sidebar.number_input("Positions per rack", 1, 100, 4)
building = st.sidebar.text_input("Building", "Building A")
floor = st.sidebar.number_input("Floor", 1, 50, 1)
room = st.sidebar.text_input("Room", "102")

st.header("➕ Add a Book")
c1,c2,c3 = st.columns(3)
with c1:
    name = st.text_input("Book name")
    author = st.text_input("Author")
with c2:
    isbn = st.text_input("ISBN")
    category = st.text_input("Category")
with c3:
    demand = st.selectbox("Borrowing demand", ["High","Medium","Low"])
    if st.button("Add Book", use_container_width=True):
        if name.strip() and category.strip():
            add_book(name.strip(),author.strip(),isbn.strip(),category.strip(),demand)
            st.success("Book added.")
            st.rerun()
        else:
            st.warning("Book name and category are required.")

c1,c2 = st.columns(2)
with c1:
    if st.button("📦 Load Sample Books", use_container_width=True):
        clear_books()
        load_samples()
        st.session_state.pop("optimized", None)
        st.success("Sample books loaded.")
        st.rerun()
with c2:
    if st.button("🗑️ Clear All Books", use_container_width=True):
        clear_books()
        st.session_state.pop("optimized", None)
        st.success("All books deleted.")
        st.rerun()

books = get_books()

st.header("🔎 Find My Book")
if books:
    search = st.text_input("Search by title, author or ISBN")
    if search.strip():
        matches = [b for b in books if
                   search.lower() in b["name"].lower() or
                   search.lower() in b["author"].lower() or
                   search.lower() in b["isbn"].lower()]
        if matches:
            for b in matches:
                st.success(f"📚 {b['name']} — {b['availability']}")
                if b["building"]:
                    st.info(
                        f"📍 {b['building']} → Floor {b['floor']} → "
                        f"Room {b['room']} → Rack {b['rack']} → "
                        f"Shelf {b['shelf']} → Position {b['position']}"
                    )
                else:
                    st.warning("Location not assigned yet. Run optimization.")
        else:
            st.error("Book not found.")

st.header("📖 Current Library Books")
if books:
    data = []
    for b in books:
        loc = (f"{b['building']} → Floor {b['floor']} → Room {b['room']} → "
               f"Rack {b['rack']} → Shelf {b['shelf']} → Position {b['position']}"
               if b["building"] else "Not assigned")
        data.append({
            "Book":b["name"], "Author":b["author"], "Category":b["category"],
            "Demand":b["demand"], "Priority":b["priority"], "Location":loc
        })
    st.dataframe(data, use_container_width=True)
else:
    st.info("Add books or load sample books.")

if books:
    st.header("🚀 Optimize Arrangement")
    if st.button("🚀 Optimize Books & Generate Locations",
                 type="primary", use_container_width=True):
        result_books = [dict(b) for b in books]
        racks = optimize(result_books, rack_count, capacity, building, floor, room)
        save_locations(result_books)
        st.session_state["optimized"] = (result_books, racks)
        st.success("Optimization completed and exact locations saved.")

if "optimized" in st.session_state:
    result_books, racks = st.session_state["optimized"]
    st.header("🏆 Optimized Arrangement & Exact Locations")

    assigned = [b for b in result_books if b.get("assigned")]
    a,b,c = st.columns(3)
    a.metric("Total Books", len(result_books))
    b.metric("Assigned Books", len(assigned))
    c.metric("Total Positions", rack_count * capacity)

    for rack in racks:
        st.markdown(f"## 🗄️ Rack {rack['rack']} — Shelf 1")
        for book in rack["books"]:
            with st.expander(f"📕 Position {book['position']} — {book['name']}"):
                st.write(f"**Author:** {book['author']}")
                st.write(f"**Category:** {book['category']}")
                st.write(f"**Demand:** {book['demand']}")
                st.success(f"📍 {book['location']}")
                st.markdown("### 💡 Why is this book here?")
                st.write(book["reason"])

st.header("🧠 How the Optimizer Works")
st.markdown("""
1. High-demand books get higher priority.
2. Books are processed from highest priority to lowest.
3. Every available rack is checked.
4. Same-category grouping, accessibility and capacity are scored.
5. The highest-scoring rack is selected.
6. The system assigns an exact location:
   **Building → Floor → Room → Rack → Shelf → Position**
7. The actual reasons are displayed with the location.
""")
st.warning("Greedy is a practical heuristic; it does not guarantee a globally optimal arrangement for every possible constraint.")
