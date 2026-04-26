#!/usr/bin/env bash
# build.sh — Render build script

# Install dependencies
pip install -r requirements.txt

# Train the model (generates artifacts if not present)
python model_trainer.py

# Initialize the database
python -c "from app import app, db; app.app_context().push(); db.create_all(); print('DB created!')"