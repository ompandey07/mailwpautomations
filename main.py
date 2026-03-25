from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import json
import urllib.parse

load_dotenv()

try:
    from groq import Groq
except ImportError:
    Groq = None

app = FastAPI(title="Lead Engine")
templates = Jinja2Templates(directory="templates")

# ─── Request Models ──────────────────────────────────────────────
class SearchRequest(BaseModel):
    business_type: str
    location: str

class EmailRequest(BaseModel):
    to_email: str
    company_name: str
    business_type: str

class WhatsAppRequest(BaseModel):
    phone: str
    company_name: str
    business_type: str

# ─── Helper: Build Nepali message ────────────────────────────────
def build_message_plain(business_type: str, company_name: str) -> str:
    return f"""Hello, मेरो नाम Om Pandey हो।

म तपाईंको व्यवसाय ({business_type} — {company_name}) हेर्दै गर्दा मैले देखेँ कि तपाईंको प्रोडक्टहरू निकै राम्रो छन् र युवाहरूका लागि धेरै potential छ। तर अहिलेको समयमा strong digital presence नभएसम्म धेरै ग्राहकसम्म पुग्न गाह्रो हुन्छ।

म तपाईंलाई एक professional website, social media optimization, र simple automation system बनाउन मद्दत गर्न सक्छु, जसले तपाईंको प्रोडक्टहरूलाई online राम्रोसँग showcase गर्छ र direct leads तथा orders ल्याउन सहयोग गर्छ।

यसबाट तपाईंको:
• Online visibility बढ्छ
• Customer trust improve हुन्छ
• Direct orders र inquiries बढ्छ

यदि तपाईं interested हुनुहुन्छ भने म तपाईंलाई छोटो demo वा plan share गर्न सक्छु।

धन्यवाद 🙏

Om Pandey
📧 iamompandey.it@gmail.com
📱 +977-9805533806"""


def build_message_html(business_type: str, company_name: str) -> str:
    return f"""
<div style="font-family:'Segoe UI',Arial,sans-serif;max-width:600px;margin:auto;
     background:#111827;color:#e5e7eb;padding:30px;border-radius:12px;
     border:1px solid #374151;">
  <div style="text-align:center;margin-bottom:20px;">
    <h2 style="color:#06b6d4;margin:0;">Digital Growth Proposal</h2>
    <p style="color:#9ca3af;font-size:13px;">for {company_name}</p>
  </div>
  <p>Hello, मेरो नाम <strong style="color:#06b6d4;">Om Pandey</strong> हो।</p>
  <p>म तपाईंको व्यवसाय (<strong style="color:#a78bfa;">{business_type}</strong>) हेर्दै गर्दा
  मैले देखेँ कि तपाईंको प्रोडक्टहरू निकै राम्रो छन् र युवाहरूका लागि धेरै
  potential छ। तर अहिलेको समयमा strong digital presence नभएसम्म धेरै
  ग्राहकसम्म पुग्न गाह्रो हुन्छ।</p>
  <p>म तपाईंलाई एक <strong>professional website</strong>,
  <strong>social media optimization</strong>, र <strong>simple automation system</strong>
  बनाउन मद्दत गर्न सक्छु, जसले तपाईंको प्रोडक्टहरूलाई online राम्रोसँग
  showcase गर्छ र direct leads तथा orders ल्याउन सहयोग गर्छ।</p>
  <div style="background:#1f2937;padding:15px;border-radius:8px;margin:15px 0;
       border-left:3px solid #06b6d4;">
    <p style="margin:0 0 8px;"><strong>यसबाट तपाईंको:</strong></p>
    <p style="margin:4px 0;">✅ Online visibility बढ्छ</p>
    <p style="margin:4px 0;">✅ Customer trust improve हुन्छ</p>
    <p style="margin:4px 0;">✅ Direct orders र inquiries बढ्छ</p>
  </div>
  <p>यदि तपाईं interested हुनुहुन्छ भने म तपाईंलाई छोटो demo वा plan
  share गर्न सक्छु।</p>
  <p style="font-size:18px;">धन्यवाद 🙏</p>
  <hr style="border-color:#374151;margin:20px 0;">
  <div style="text-align:center;color:#9ca3af;font-size:13px;">
    <p style="margin:4px 0;"><strong style="color:#e5e7eb;">Om Pandey</strong></p>
    <p style="margin:4px 0;">📧 iamompandey.it@gmail.com</p>
    <p style="margin:4px 0;">📱 +977-9805533806</p>
  </div>
</div>"""

# ─── Routes ──────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/api/search")
async def search_businesses(data: SearchRequest):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return JSONResponse({"error": "GROQ_API_KEY not set in .env"}, status_code=500)
    if Groq is None:
        return JSONResponse({"error": "groq package not installed"}, status_code=500)

    client = Groq(api_key=api_key)

    prompt = f"""You are a lead-generation assistant.
Generate exactly 8 realistic business leads for "{data.business_type}" in "{data.location}".
Return ONLY a valid JSON array (no markdown, no explanation). Each object must have exactly:
  "company_name" (string — realistic local name)
  "email"        (string — realistic business email)
  "contact_no"   (string — local phone number with country code)
Example:
[{{"company_name":"Sunrise Electronics","email":"info@sunrise.com","contact_no":"+977-9801234567"}}]
"""

    try:
        chat = client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You return ONLY valid JSON. No markdown fences."},
                {"role": "user",   "content": prompt}
            ],
            model="llama-3.3-70b-versatile",
            temperature=0.7,
            max_tokens=2000,
        )
        raw = chat.choices[0].message.content.strip()

        start = raw.find("[")
        end   = raw.rfind("]") + 1
        if start == -1 or end == 0:
            return JSONResponse({"error": "AI did not return valid JSON", "raw": raw}, status_code=500)

        businesses = json.loads(raw[start:end])
        return JSONResponse({"businesses": businesses, "business_type": data.business_type})

    except json.JSONDecodeError as e:
        return JSONResponse({"error": f"JSON parse error: {str(e)}"}, status_code=500)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/api/send-email")
async def send_email(data: EmailRequest):
    sender   = os.getenv("SENDER_EMAIL", "iamompandey.it@gmail.com")
    password = os.getenv("EMAIL_APP_PASSWORD")

    if not password:
        return JSONResponse({"error": "EMAIL_APP_PASSWORD not set in .env"}, status_code=500)

    html_body = build_message_html(data.business_type, data.company_name)

    msg = MIMEMultipart("alternative")
    msg["From"]    = f"Om Pandey <{sender}>"
    msg["To"]      = data.to_email
    msg["Subject"] = f"🚀 Digital Growth Proposal for {data.company_name}"
    msg.attach(MIMEText(build_message_plain(data.business_type, data.company_name), "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender, password)
            server.sendmail(sender, data.to_email, msg.as_string())
        return JSONResponse({"success": True, "message": f"Email sent to {data.to_email}!"})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/api/whatsapp-link")
async def whatsapp_link(data: WhatsAppRequest):
    text    = build_message_plain(data.business_type, data.company_name)
    encoded = urllib.parse.quote(text)
    phone   = data.phone.replace("+", "").replace("-", "").replace(" ", "")
    if not phone.startswith("977") and len(phone) == 10:
        phone = "977" + phone
    url = f"https://wa.me/{phone}?text={encoded}"
    return JSONResponse({"url": url})


# ─── Run ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)