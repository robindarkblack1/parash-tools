import yt_dlp as yt
import os, random, string
from flask_mail import Message
from parts.extenstion import mail
from parts.config import Config


def download_yt(url):
    download_dir = "static/download"
    if not os.path.exists(download_dir):
        os.makedirs(download_dir)
    ydl_opts = {
        'outtmpl': os.path.join(download_dir, '%(title)s.%(ext)s'),
        'format': 'best',
        'sanitize_filename': True,
        'cookiefile': 'parts/cookies.txt'
    }
    with yt.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        full_path = ydl.prepare_filename(info)
        filename = os.path.basename(full_path)
    return filename


def delete_file(filename):
    fullpath = os.path.join("static/download", filename)
    if os.path.exists(fullpath):
        os.remove(fullpath)
    return None


def generate_otp(length=6):
    return ''.join(random.choices(string.digits, k=length))


def send_otp(email_address: str, otp_code: str, purpose: str = "verification"):
    """Send a beautiful HTML OTP email."""
    subject_map = {
        "verification": "Verify your Parash Tools account",
        "reset":        "Reset your Parash Tools password",
    }
    subject = subject_map.get(purpose, "Your Parash Tools OTP")

    html_body = f"""
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"></head>
<body style="margin:0;padding:0;background:#080c14;font-family:'Inter',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#080c14;padding:40px 20px;">
    <tr><td align="center">
      <table width="540" cellpadding="0" cellspacing="0" style="max-width:540px;width:100%;">

        <!-- Header -->
        <tr><td style="background:linear-gradient(135deg,#1a1f3a,#0d1220);border:1px solid rgba(99,102,241,0.25);border-bottom:none;border-radius:16px 16px 0 0;padding:32px 40px;text-align:center;">
          <div style="display:inline-flex;align-items:center;gap:10px;">
            <span style="width:10px;height:10px;background:#6366f1;border-radius:50%;display:inline-block;"></span>
            <span style="font-size:1.3rem;font-weight:700;color:#f1f5f9;letter-spacing:-0.02em;">Parash Tools</span>
          </div>
        </td></tr>

        <!-- Body -->
        <tr><td style="background:#0d1220;border:1px solid rgba(99,102,241,0.15);border-top:none;border-bottom:none;padding:40px;">
          <h1 style="font-size:1.4rem;font-weight:700;color:#f1f5f9;margin:0 0 12px;">
            {"Verify your email" if purpose == "verification" else "Reset your password"}
          </h1>
          <p style="color:#94a3b8;font-size:0.95rem;line-height:1.6;margin:0 0 32px;">
            {"Use the code below to verify your Parash Tools account. It expires in <strong style='color:#f1f5f9;'>10 minutes</strong>." if purpose == "verification" 
             else "Use the code below to reset your password. It expires in <strong style='color:#f1f5f9;'>10 minutes</strong>."}
          </p>

          <!-- OTP Box -->
          <div style="background:#111827;border:1px solid rgba(99,102,241,0.3);border-radius:12px;padding:28px;text-align:center;margin-bottom:32px;">
            <p style="color:#94a3b8;font-size:0.8rem;font-weight:600;letter-spacing:0.1em;text-transform:uppercase;margin:0 0 12px;">Your One-Time Code</p>
            <div style="font-size:2.8rem;font-weight:800;letter-spacing:0.22em;color:#818cf8;font-family:monospace;">
              {otp_code}
            </div>
          </div>

          <p style="color:#64748b;font-size:0.82rem;line-height:1.6;margin:0;">
            If you didn't request this, you can safely ignore this email. Never share your OTP with anyone — Parash Tools will never ask for it.
          </p>
        </td></tr>

        <!-- Footer -->
        <tr><td style="background:#080c14;border:1px solid rgba(99,102,241,0.1);border-top:none;border-radius:0 0 16px 16px;padding:20px 40px;text-align:center;">
          <p style="color:#334155;font-size:0.78rem;margin:0;">© 2025 {Config.SITE_NAME} &bull; <a href="{Config.SITE_DOMAIN}" style="color:#6366f1;text-decoration:none;">{Config.SITE_DOMAIN.replace('https://','')}</a></p>
        </td></tr>

      </table>
    </td></tr>
  </table>
</body>
</html>
"""
    msg = Message(
        subject=subject,
        sender=(Config.SITE_NAME, Config.MAIL_USERNAME or Config.SITE_EMAIL),
        recipients=[email_address]
    )
    msg.html = html_body
    msg.body = f"Your Parash Tools OTP is: {otp_code}\nExpires in 10 minutes."
    mail.send(msg)