import pandas as pd
from pathlib import Path
from mlxtend.preprocessing import TransactionEncoder

TURNOVER_WEIGHT_MAP = {
    "cepat": 0,   # Leader (produk pancingan, bukan target kuras stok)
    "lambat": 1,  # Follower prioritas menengah (tetap masuk kandidat)
    "mati": 2,    # Follower prioritas utama (dead-stock)
}

# Mengarah otomatis ke folder root 'bundle-clear' dari mana pun kode dijalankan
BASE_DIR = Path(__file__).resolve().parents[1]

def load_data(
    transaksi_path: str | Path = BASE_DIR / "data/raw/transaksi_V3.csv",
    produk_path: str | Path = BASE_DIR / "data/raw/produk_V3.csv",
    stok_path: str | Path = BASE_DIR / "data/raw/stok_harian_V3.csv",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df_trx = pd.read_csv(transaksi_path)
    df_prod = pd.read_csv(produk_path)
    df_stok = pd.read_csv(stok_path)
    return df_trx, df_prod, df_stok

def prepare_product_catalog(
    df_prod: pd.DataFrame,
    df_stok: pd.DataFrame,
    min_stock: int = 1,
) -> pd.DataFrame:
    """Menggabungkan master produk dengan stok terkini & menstandarkan status perputaran."""
    latest_date = df_stok["tanggal"].max()
    latest_stok = df_stok[df_stok["tanggal"] == latest_date][["sku_id", "stok_akhir"]]

    catalog = df_prod.merge(latest_stok, on="sku_id", how="left")
    catalog["stok_akhir"] = catalog["stok_akhir"].fillna(0)
    catalog["perputaran"] = catalog["perputaran"].astype(str).str.lower().str.strip()
    catalog["bobot_prioritas"] = (
        catalog["perputaran"]
        .map(TURNOVER_WEIGHT_MAP)
        .fillna(0)
        .astype(int)
    )
    # Hanya pertahankan produk yang stoknya masih tersedia untuk di-bundle
    catalog = catalog[catalog["stok_akhir"] >= min_stock].copy()
    return catalog


def build_transaction_matrix(
    df_trx: pd.DataFrame,
    valid_skus: set[str],
) -> pd.DataFrame:
    """Mengubah transaksi menjadi matriks boolean one-hot per transaksi_id."""
    filtered_trx = df_trx[df_trx["sku_id"].isin(valid_skus)]
    baskets = (
        filtered_trx.groupby("transaksi_id")["sku_id"]
        .apply(lambda items: list(set(items)))
        .tolist()
    )

    te = TransactionEncoder()
    te_ary = te.fit(baskets).transform(baskets)
    return pd.DataFrame(te_ary, columns=te.columns_)