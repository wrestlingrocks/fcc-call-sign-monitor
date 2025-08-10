import os
import requests
import pandas as pd
from datetime import datetime, timedelta
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
import zipfile

# 🔧 Configuration
ZIP_CODES = os.getenv("ZIP_CODES", "").split(",")
SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
EMAIL_TO = os.getenv("EMAIL_TO")
FCC_DATA_URL = "https://data.fcc.gov/download/pub/uls/complete/l_amat.zip"

def download_fcc_data():
    response = requests.get(FCC_DATA_URL)
    if response.status_code == 200:
        with open("amateur.zip", "wb") as f:
            f.write(response.content)
        return True
    print("❌ Failed to download FCC data.")
    return False

def extract_and_filter():
    with zipfile.ZipFile("amateur.zip", "r") as zip_ref:
        zip_ref.extractall("fcc_data")

    df = pd.read_csv("fcc_data/AM.dat", sep="|", header=None, encoding="latin1")
    df.columns = [
        "callsign", "status", "name", "address", "city", "state", "zip",
        "grant_date", "expiry", "cancel_date", "classification", "group",
        "region", "trustee", "other"
    ]

    df = df[df["state"] == "WY"]
    df = df[df["zip"].astype(str).str[:5].isin(ZIP_CODES)]
    df = df[df["status"] == "A"]
    return df

def get_expiring_licenses(df):
    df["expiry"] = pd.to_datetime(df["expiry"], errors="coerce")
    today = datetime.today()
    soon = today + timedelta(days=30)
    return df[(df["expiry"] >= today) & (df["expiry"] <= soon)]

def format_new_licenses(df):
    if df.empty:
        return "No new amateur radio licenses found in Sweetwater County today."
    lines = [f"{row['callsign']} - {row['name']} ({row['city']}, {row['zip']})"
             for _, row in df.iterrows()]
    return "📡 New FCC Call Signs:\n\n" + "\n".join(lines)

def format_expiring_licenses(df):
    if df.empty:
        return None
    lines = [f"{row['callsign']} - {row['name']} expires on {row['expiry'].date()} ({row['city']}, {row['zip']})"
             for _, row in df.iterrows()]
    return "⚠️ Licenses Expiring Soon:\n\n" + "\n.join(lines)

def send_email(content, subject):
    message = Mail(
        from_email="noreply@yourdomain.com",
        to_emails=EMAIL_TO,
        subject=subject,
        plain_text_content=content
    )
    try:
        sg = SendGridAPIClient(SENDGRID_API_KEY)
        response = sg.send(message)
        print(f"✅ Email sent: {response.status_code}")
    except Exception as e:
        print(f"❌ Error sending email: {e}")

def main():
    print(f"📅 Running FCC Monitor: {datetime.now()}")
    if download_fcc_data():
        df = extract_and_filter()

        # New licenses
        new_content = format_new_licenses(df)
        send_email(new_content, subject="📡 New FCC Call Signs in Sweetwater County")

        # Expiring licenses
        expiring_df = get_expiring_licenses(df)
        expiring_content = format_expiring_licenses(expiring_df)
        if expiring_content:
            send_email(expiring_content, subject="⚠️ FCC Licenses Expiring Soon")

if __name__ == "__main__":
    main()