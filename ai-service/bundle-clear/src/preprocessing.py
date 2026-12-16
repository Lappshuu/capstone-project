"""Tahap preprocessing Bundle-Clear: memuat data dan membentuk matriks keranjang.

Alur: ``load_data`` -> ``prepare_product_catalog`` -> ``build_transaction_matrix``.
Semua fungsi murni (tidak menulis file) sehingga aman dipanggil berulang kali.
"""

import pandas as pd
from pathlib import Path
from mlxtend.preprocessing import TransactionEncoder

from src.config import TURNOVER_WEIGHTS

# Alias lama dipertahankan agar import lama tidak rusak; sumber truth ada di config.
TURNOVER_WEIGHT_MAP = TURNOVER_WEIGHTS

# Mengarah otomatis ke folder root 'bundle-clear' dari mana pun kode dijalankan
BASE_DIR = Path(__file__).resolve().parents[1]


def load_data(
    transaksi_path: str | Path = BASE_DIR / "data/raw/transaksi_V3.csv",
    produk_path: str | Path = BASE_DIR / "data/raw/produk_V3.csv",
    stok_path: str | Path = BASE_DIR / "data/raw/stok_harian_V3.csv",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Muat tiga CSV mentah yang dipakai eksperimen.

    Parameters
    ----------
    transaksi_path : str | Path
        CSV transaksi. Kolom wajib: ``transaksi_id``, ``sku_id``.
    produk_path : str | Path
        CSV master produk. Kolom wajib: ``sku_id``, ``nama_produk``,
        ``harga_jual``, ``harga_beli``, ``perputaran``, ``kategori``.
    stok_path : str | Path
        CSV stok harian. Kolom wajib: ``tanggal``, ``sku_id``, ``stok_akhir``.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]
        ``(df_trx, df_prod, df_stok)`` dalam urutan tersebut.

    Contoh
    ------
    >>> trx, prod, stok = load_data()
    """
    df_trx = pd.read_csv(transaksi_path)
    df_prod = pd.read_csv(produk_path)
    df_stok = pd.read_csv(stok_path)
    return df_trx, df_prod, df_stok


def prepare_product_catalog(
    df_prod: pd.DataFrame,
    df_stok: pd.DataFrame,
    min_stock: int = 1,
) -> pd.DataFrame:
    """Gabungkan master produk dengan stok tanggal terakhir dan bobot urgensi.

    Langkah
    -------
    1. Ambil baris stok pada ``tanggal`` maksimum (stok terkini).
    2. Left-join ke master produk pada ``sku_id``; stok kosong diisi 0.
    3. Standarkan ``perputaran`` menjadi huruf kecil tanpa spasi.
    4. Tambah ``bobot_prioritas`` dari ``config.TURNOVER_WEIGHTS``.
    5. Buang produk dengan ``stok_akhir < min_stock``.

    Parameters
    ----------
    df_prod : pd.DataFrame
        Master produk dari ``load_data``.
    df_stok : pd.DataFrame
        Stok harian dari ``load_data``.
    min_stock : int, default 1
        Stok minimum agar SKU boleh masuk kandidat bundle.

    Returns
    -------
    pd.DataFrame
        Katalog dengan kolom tambahan ``stok_akhir`` dan ``bobot_prioritas``.

    Contoh
    ------
    >>> catalog = prepare_product_catalog(df_prod, df_stok, min_stock=1)
    >>> catalog["bobot_prioritas"].value_counts().to_dict()
    {1: 20, 0: 17, 2: 12}
    """
    latest_date = df_stok["tanggal"].max()
    latest_stok = df_stok[df_stok["tanggal"] == latest_date][["sku_id", "stok_akhir"]]

    catalog = df_prod.merge(latest_stok, on="sku_id", how="left")
    catalog["stok_akhir"] = catalog["stok_akhir"].fillna(0)
    catalog["perputaran"] = catalog["perputaran"].astype(str).str.lower().str.strip()
    catalog["bobot_prioritas"] = (
        catalog["perputaran"]
        .map(TURNOVER_WEIGHTS)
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
    """Ubah transaksi menjadi matriks boolean one-hot per ``transaksi_id``.

    Setiap transaksi dibersihkan: SKU di luar ``valid_skus`` dibuang, duplikat
    SKU dalam satu transaksi dihapus (keranjang = himpunan), lalu dienkripsi
    dengan ``TransactionEncoder`` dari mlxtend.

    Parameters
    ----------
    df_trx : pd.DataFrame
        Transaksi mentah dengan kolom ``transaksi_id`` dan ``sku_id``.
    valid_skus : set[str]
        SKU yang lolos filter katalog (stok tersedia).

    Returns
    -------
    pd.DataFrame
        DataFrame boolean berukuran ``(n_transaksi, n_sku)``. Index = urutan
        keranjang hasil ``groupby``, kolom = SKU terurut, nilai ``True`` artinya
        SKU dibeli dalam keranjang tersebut.

    Contoh
    ------
    >>> matrix = build_transaction_matrix(df_trx, set(catalog["sku_id"]))
    >>> matrix.shape
    (4237, 49)
    """
    filtered_trx = df_trx[df_trx["sku_id"].isin(valid_skus)]
    baskets = (
        filtered_trx.groupby("transaksi_id")["sku_id"]
        .apply(lambda items: list(set(items)))
        .tolist()
    )

    te = TransactionEncoder()
    te_ary = te.fit(baskets).transform(baskets)
    return pd.DataFrame(te_ary, columns=te.columns_)
