"""
Corre isto UMA VEZ na consola Bash da PythonAnywhere (depois de git pull):

    cd ~/lista-compras
    python3.10 merge_products.py

Junta produtos que so diferem na marca/formato e tira o sufixo "PD" dos nomes,
tanto na lista (shopping_list) como no historico (purchase_items), para o
preco medio continuar a ser calculado com o historico. Idempotente.
"""
import os
import re
import sqlite3
import sys

DB_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "compras.db")

MERGES = {
    "Café moído": ["Café Brasil Mu 220g", "Café Mu Int.Bel 200g", "Café Mu Intenso 250g",
                    "Café Mu Portug. 220g", "Café Moído Auchan"],
    "Leite M/G 1L": ["Leite M/G Terra Alegre", "Leite MG Auchan Açores", "Leite UHT MG Gresso"],
    "Polpa de tomate": ["Polpa Tomate Auchan", "Polpa Tomate Manj. Ore PD"],
    "Queijo São Jorge": ["Queijo São Jorge 7M 300g", "Queijo S. Jorge Auchan"],
    "Cebola": ["Cebola 2kg", "Cebola Granel"],
    "Ovos M/L": ["Ovo M/L Matinado 12un", "Ovos M Saborosos 24un"],
    "Chá preto": ["Chá Preto Ch. PD 20sq", "Chá Preto PD 4x22,6g"],
    "Bolachas Cracker": ["B.Cracker PD 200g", "B.Cracker PD14x35,7g"],
    "Batata doce": ["Batata Doce Amarela", "Batata Doce Laranja"],
    "Tomate": ["Tomate Alongado", "Tomate Rosa Seleção"],
    "Bebida vegetal 1L": ["Bebida Amêndoa s/açúcar 1L", "Bebida Amêndoa/Aveia 1L", "Bebida Aveia 0% 1L",
                           "Bebida Aveia Sab.Leite 1L"],
    "Cápsulas Chave D'Ouro": ["Caps Ar Chave D'Ouro", "Caps Pr Chave D'Ouro"],
}
# nomes alternativos (variantes de leitura dos recibos) que tambem entram nos grupos
ALIASES = {
    "Bebida Amêndoa S/Açúcar PD 1L": "Bebida vegetal 1L",
    "Bebida Amêndoa/Aveia PD 1L": "Bebida vegetal 1L",
    "Bebida Aveia 0% PD 1L": "Bebida vegetal 1L",
    "Bebida Aveia Sabor Leite PD 1L": "Bebida vegetal 1L",
    "Weetabix 430g": "Cereais Weetabix 430g",
}


def strip_pd(name):
    n = re.sub(r"\s+PD\b", "", name)
    n = re.sub(r"\bPD(?=\d)", "", n)
    return re.sub(r"\s{2,}", " ", n).strip()


def target_map():
    m = {}
    for new, olds in MERGES.items():
        for o in olds:
            m[o.lower()] = new
    for o, new in ALIASES.items():
        m[o.lower()] = new
    return m


def resolve(name, tmap):
    return tmap.get(name.lower()) or strip_pd(name)


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    tmap = target_map()

    # historico: renomeia
    n_hist = 0
    for r in conn.execute("SELECT id, product_name FROM purchase_items").fetchall():
        new = resolve(r["product_name"], tmap)
        if new != r["product_name"]:
            conn.execute("UPDATE purchase_items SET product_name=? WHERE id=?", (new, r["id"]))
            n_hist += 1

    # lista: renomeia/junta (mantem a linha mais antiga de cada nome final)
    groups = {}
    for r in conn.execute("SELECT * FROM shopping_list ORDER BY id").fetchall():
        groups.setdefault(resolve(r["product_name"], tmap).lower(), []).append(r)
    n_ren = n_del = 0
    for rows in groups.values():
        keep = rows[0]
        final = resolve(keep["product_name"], tmap)
        selected = max(r["bought"] for r in rows)
        qty = max(r["desired_qty"] for r in rows) if selected else keep["desired_qty"]
        price = next((r["unit_price"] for r in rows if r["unit_price"]), None)
        conn.execute(
            "UPDATE shopping_list SET product_name=?, bought=?, desired_qty=?, unit_price=? WHERE id=?",
            (final, selected, qty, price, keep["id"]),
        )
        if final != keep["product_name"]:
            n_ren += 1
        for r in rows[1:]:
            conn.execute("DELETE FROM shopping_list WHERE id=?", (r["id"],))
            n_del += 1
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM shopping_list").fetchone()[0]
    print(f"historico: {n_hist} linhas renomeadas; lista: {n_ren} renomeados, {n_del} removidos (juntos); total agora {total}")


if __name__ == "__main__":
    main()
