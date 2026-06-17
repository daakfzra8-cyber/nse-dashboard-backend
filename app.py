"""
NSE Dashboard Backend — Angel One SmartAPI Proxy
This server sits between your browser dashboard and Angel One's API,
solving the CORS problem. It does NOT store your credentials anywhere —
they pass through on each request and are never logged or saved.
"""

import os
import time
import pyotp
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # Allow requests from any origin (your dashboard HTML)

ANGEL_BASE = "https://apiconnect.angelone.in"

COMMON_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "X-UserType": "USER",
    "X-SourceID": "WEB",
    "X-ClientLocalIP": "192.168.1.1",
    "X-ClientPublicIP": "106.193.147.98",
    "X-MACAddress": "00:00:00:00:00:00",
}


@app.route("/")
def home():
    return jsonify({"status": "ok", "message": "NSE Dashboard backend is running"})


@app.route("/login", methods=["POST"])
def login():
    """
    Expects JSON: { client_id, pin, totp_secret, api_key }
    totp_secret is the 32-character secret key (not the 6-digit code) —
    the server generates the live 6-digit code itself using pyotp,
    so it always matches the current time window.
    """
    data = request.get_json(force=True)
    client_id = data.get("client_id")
    pin = data.get("pin")
    totp_secret = data.get("totp_secret")
    api_key = data.get("api_key")

    if not all([client_id, pin, totp_secret, api_key]):
        return jsonify({"status": False, "message": "Missing fields"}), 400

    try:
        totp_code = pyotp.TOTP(totp_secret).now()
    except Exception as e:
        return jsonify({"status": False, "message": f"Invalid TOTP secret: {e}"}), 400

    headers = dict(COMMON_HEADERS)
    headers["X-PrivateKey"] = api_key

    payload = {
        "clientcode": client_id,
        "password": pin,
        "totp": totp_code,
    }

    try:
        resp = requests.post(
            f"{ANGEL_BASE}/rest/auth/angelbroking/user/v1/loginByPassword",
            json=payload,
            headers=headers,
            timeout=10,
        )
        result = resp.json()
    except Exception as e:
        return jsonify({"status": False, "message": f"Request failed: {e}"}), 502

    return jsonify(result)


def get_auth_headers():
    """Build headers using token + api_key passed from client on each request."""
    token = request.headers.get("X-Auth-Token")
    api_key = request.headers.get("X-Api-Key")
    headers = dict(COMMON_HEADERS)
    headers["Authorization"] = f"Bearer {token}"
    headers["X-PrivateKey"] = api_key
    return headers


@app.route("/gainers-losers", methods=["POST"])
def gainers_losers():
    """
    Body: { "datatype": "PercPriceGainers" | "PercPriceLosers", "expirytype": "NEAR" }
    Requires headers: X-Auth-Token, X-Api-Key
    """
    body = request.get_json(force=True)
    headers = get_auth_headers()

    try:
        resp = requests.post(
            f"{ANGEL_BASE}/rest/secure/angelbroking/market/v1/gainersLosers",
            json=body,
            headers=headers,
            timeout=10,
        )
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 502


@app.route("/ltp", methods=["POST"])
def ltp_data():
    """
    Body: { "exchange": "NSE", "tradingsymbol": "SBIN-EQ", "symboltoken": "3045" }
    """
    body = request.get_json(force=True)
    headers = get_auth_headers()

    try:
        resp = requests.post(
            f"{ANGEL_BASE}/rest/secure/angelbroking/order/v1/getLtpData",
            json=body,
            headers=headers,
            timeout=10,
        )
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 502


@app.route("/market-data", methods=["POST"])
def market_data():
    """
    Body: { "mode": "FULL", "exchangeTokens": { "NSE": ["26000", "26009"] } }
    26000 = NIFTY 50 index token, 26009 = NIFTY BANK index token
    """
    body = request.get_json(force=True)
    headers = get_auth_headers()

    try:
        resp = requests.post(
            f"{ANGEL_BASE}/rest/secure/angelbroking/market/v1/quote/",
            json=body,
            headers=headers,
            timeout=10,
        )
        return jsonify(resp.json())
    except Exception as e:
        return jsonify({"status": False, "message": str(e)}), 502


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
