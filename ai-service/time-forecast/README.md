# Time-Forecast (AI Service Workspace)

Workspace eksperimen untuk fitur **Smart Stock-Up / Time-Forecast**.

## Cara menjalankan

Jalankan semua perintah dari folder ini:

`ash
cd ai-service/time-forecast
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m src.train_pipeline --no-backtest
python -m uvicorn src.api.main:app --reload --port 8000
`

## Catatan
- Folder ini dibuat terpisah agar eksperimen time-forecast tidak mengganggu folder/layanan lain.
- Jangan commit file .env berisi kredensial.
