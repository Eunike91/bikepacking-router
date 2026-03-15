#!/bin/bash

echo "Stopping any running servers..."
pkill -f "python.*app.py"
sleep 2

echo "Clearing Python cache..."
find /Users/sabrina/bikepacking-router -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null
find /Users/sabrina/bikepacking-router -name "*.pyc" -delete 2>/dev/null

echo "Starting server on port 5001..."
cd /Users/sabrina/bikepacking-router
PORT=5001 python3 app.py

