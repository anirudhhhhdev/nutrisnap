# Progress

Licensed photos are being collected from Wikimedia Commons (`backend/ml/licensed/collect.py`; about 70 classes, limited by Wikimedia's request limits).
It saves after every class and continues where it stopped: `cd backend && .venv/bin/python -m ml.licensed.collect list`, then `… fetch`.
