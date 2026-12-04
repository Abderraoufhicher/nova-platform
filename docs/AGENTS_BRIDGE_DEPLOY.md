# ربط منصة NOVA بفريق الوكلاء الستة على Render — دليل التشغيل الفعلي

النشر في مستودع الوكلاء جاهز: `AbderraoufHicher/nova-procurement-agents` يحتوي الآن على
`render.yaml` + `docs/DEPLOY_RENDER.md` (commit `ffcc5bd9`) ينشران:

- **nova-agents-bridge** (web service): `uvicorn agents.api_bridge:app` — الجسر المُصادق الذي يستدعيه `app/procurement/agent_control.py` عبر `POST /api/tasks/{task}` و `POST /api/rfq-team/start`.
- **nova-agents-team** (worker): الوكلاء الستة في وضع Agentverse Mailbox عبر `agents/run_procurement_team.py`.

## 1) النشر من لوحة Render

Render → New → Blueprint → مستودع `AbderraoufHicher/nova-procurement-agents` → املأ كل متغيرات `sync: false` (بذور الوكلاء، العناوين، التوكنات، الأسرار) → Apply.

## 2) الربط من جهة المنصة (nova-api على Render)

في خدمة `nova-api` → Environment:

```
PROCUREMENT_AGENT_GATEWAY_URL=https://<رابط nova-agents-bridge بعد النشر>
PROCUREMENT_AGENT_GATEWAY_TOKEN=<نفس قيمة NOVA_BRIDGE_API_TOKEN في الجسر>
```

ثم **Deploy** لخدمة nova-api. هذان المتغيران فقط هما ما يفتح مسار
`/procurement/companies/{id}/.../agent-tasks` في `agent_control.py`، وبدونهما كل مهمة تعود
"agent bridge is not connected to NOVA Platform".

## 3) التحقق النهائي

1. `GET https://<bridge>/api/health` → 200
2. واجهة NOVA → صفحة Agent Control → الوكلاء الستة وحالة الجسر
3. أرسل مهمة اختبارية (request_id إلزامي) → `{"task": ..., "status": "completed", "result": {...}}`
4. عند إصدار RFQ بوضع `ai_assisted`: يجب أن تعود `RFQAgentRun` بحالات `active/waiting_*` بدل `not_configured`

## الأمان

- `NOVA_BRIDGE_API_TOKEN` = `PROCUREMENT_AGENT_GATEWAY_TOKEN` — نفس القيمة في الطرفين، لا تُنشر في أي ملف.
- `NOVA_API_TOKEN` في الجسر = JWT لمستخدم عضو فعّال في شركة على المنصة.
