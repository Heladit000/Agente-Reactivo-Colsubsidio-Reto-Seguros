import json

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from src.db.connection import get_pool

VERIFY_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Colsubsidio — Verificar Identidad</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,sans-serif;display:flex;justify-content:center;align-items:center;min-height:100vh;background:#0d1117}
.card{background:#161b22;border:1px solid #30363d;border-radius:12px;padding:32px;width:400px;text-align:center}
.logo{font-size:28px;font-weight:700;color:#58a6ff;margin-bottom:8px}
.sub{font-size:13px;color:#8b949e;margin-bottom:24px}
.input{width:100%;padding:10px 14px;border-radius:8px;border:1px solid #30363d;background:#0d1117;
  color:#c9d1d9;font-size:14px;margin-bottom:12px}
.btn{width:100%;padding:12px;border:none;border-radius:8px;background:#1f6feb;color:#fff;font-size:15px;
  font-weight:600;cursor:pointer;margin-bottom:8px}
.btn:hover{background:#388bfd}
.hint{font-size:11px;color:#484f58}
.done{color:#3fb950;font-size:14px;display:none;margin-top:16px}
.error{color:#f85149;font-size:13px;margin-top:8px;display:none}
</style>
</head>
<body>
<div class="card">
  <div class="logo">Colsubsidio</div>
  <div class="sub">Verificación de identidad — Seguros</div>
  <div id="form-area">
    <input class="input" id="cc" placeholder="Número de cédula" maxlength="15">
    <input class="input" id="phone" placeholder="Teléfono registrado" maxlength="15">
    <button class="btn" onclick="verify()">Verificar identidad</button>
    <div class="hint">Sus datos están protegidos</div>
  </div>
  <div class="done" id="done">✅ Identidad verificada exitosamente</div>
  <div class="error" id="err">❌ Los datos no coinciden</div>
</div>
<script>
const token = window.location.pathname.split('/').pop();
async function verify() {
  const cc = document.getElementById('cc').value.trim();
  const phone = document.getElementById('phone').value.trim();
  if (!cc || !phone) return;
  try {
    const r = await fetch('/api/verify/'+token+'/confirm', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({cc, phone})
    });
    if (r.ok) {
      document.getElementById('form-area').style.display='none';
      document.getElementById('done').style.display='block';
    } else {
      document.getElementById('err').style.display='block';
    }
  } catch(e) { document.getElementById('err').style.display='block'; }
}
</script>
</body>
</html>"""

PAY_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Colsubsidio — Pago de Seguro</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,sans-serif;display:flex;justify-content:center;align-items:center;min-height:100vh;background:#0d1117}
.card{background:#161b22;border:1px solid #30363d;border-radius:12px;padding:32px;width:400px;text-align:center}
.logo{font-size:28px;font-weight:700;color:#58a6ff;margin-bottom:8px}
.sub{font-size:13px;color:#8b949e;margin-bottom:24px}
.info{font-size:14px;color:#e6edf3;margin-bottom:16px;line-height:1.5}
.input{width:100%;padding:10px 14px;border-radius:8px;border:1px solid #30363d;background:#0d1117;
  color:#c9d1d9;font-size:14px;margin-bottom:12px}
.btn{width:100%;padding:12px;border:none;border-radius:8px;background:#3fb950;color:#fff;font-size:15px;
  font-weight:600;cursor:pointer}
.btn:hover{background:#2ea043}
.hint{font-size:11px;color:#484f58;margin-top:8px}
.methods{display:flex;gap:8px;margin-bottom:16px;justify-content:center}
.mbtn{flex:1;padding:10px;border:1px solid #30363d;border-radius:8px;background:transparent;color:#c9d1d9;
  cursor:pointer;font-size:12px}
.mbtn.active{border-color:#1f6feb;background:#1f6feb33}
.done{color:#3fb950;font-size:14px;display:none;margin-top:16px}
</style>
</head>
<body>
<div class="card">
  <div class="logo">Colsubsidio</div>
  <div class="sub">Pasarela de Pago — Seguros</div>
  <div id="form-area">
    <div class="info" id="plan-info">Cargando...</div>
    <div class="methods">
      <button class="mbtn active" onclick="selectMethod(this,'card')">💳 Tarjeta</button>
      <button class="mbtn" onclick="selectMethod(this,'pse')">🏦 PSE</button>
    </div>
    <input class="input" id="card-num" placeholder="Número de tarjeta">
    <input class="input" id="card-name" placeholder="Nombre del titular">
    <button class="btn" onclick="pay()">Pagar ahora</button>
    <div class="hint">Pago simulado — no se realiza cobro real</div>
  </div>
  <div class="done" id="done">✅ Pago confirmado. Tu seguro está activo.</div>
</div>
<script>
const token = window.location.pathname.split('/').pop();
let method = 'card';
async function selectMethod(btn, m) {
  method = m;
  document.querySelectorAll('.mbtn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}
async function load() {
  try {
    const r = await fetch('/api/pay/'+token+'/info');
    const d = await r.json();
    document.getElementById('plan-info').innerHTML =
      '<b>'+d.insurance_name+'</b><br>Valor: $'+Number(d.amount).toLocaleString()+' COP';
  } catch(e) {}
}
function pay() {
  fetch('/api/pay/'+token+'/confirm', {method:'POST'}).then(r => {
    if (r.ok) {
      document.getElementById('form-area').style.display='none';
      document.getElementById('done').style.display='block';
    }
  });
}
load();
</script>
</body>
</html>"""


def create_public_router():
    router = APIRouter(tags=["public"])

    async def get_pool_dep():
        return await get_pool()

    @router.get("/verify/{token}", response_class=HTMLResponse)
    async def verify_page(token: str):
        return VERIFY_HTML

    @router.post("/api/verify/{token}/confirm")
    async def verify_confirm(token: str, pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT user_id FROM verification_tokens WHERE token = $1 AND status = 'pending'",
                token,
            )
            if not row:
                return {"status": "invalid_token"}

            user_id = str(row["user_id"])
            await conn.execute(
                "UPDATE verification_tokens SET status = 'verified', verified_at = NOW() WHERE token = $1",
                token,
            )
            await conn.execute(
                "INSERT INTO chat_messages (user_id, role, content, metadata, channel) "
                "VALUES ($1, 'system', 'Identidad verificada exitosamente.', "
                "'{\"event\": \"identity_verified\"}', 'system')",
                user_id,
            )
            await conn.execute(
                "INSERT INTO conversation_pipeline (user_id, state, step, reason) "
                "VALUES ($1, 'follow_up', 0, 'Identidad verificada')",
                user_id,
            )
        return {"status": "verified"}

    @router.get("/pay/{token}", response_class=HTMLResponse)
    async def pay_page(token: str):
        return PAY_HTML

    @router.get("/api/pay/{token}/info")
    async def pay_info(token: str, pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT insurance_id, amount_cop FROM payment_tokens WHERE token = $1 AND status = 'pending'",
                token,
            )
            if not row:
                return {"error": "invalid_token"}
            return {
                "insurance_name": row["insurance_id"].replace("_", " ").title(),
                "amount": row["amount_cop"],
            }

    @router.post("/api/pay/{token}/confirm")
    async def pay_confirm(token: str, pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT user_id, insurance_id FROM payment_tokens WHERE token = $1 AND status = 'pending'",
                token,
            )
            if not row:
                return {"status": "invalid_token"}

            user_id = str(row["user_id"])
            insurance_id = row["insurance_id"]
            await conn.execute(
                "UPDATE payment_tokens SET status = 'completed', completed_at = NOW() WHERE token = $1",
                token,
            )
            await conn.execute(
                "INSERT INTO conversions (user_id, insurance_id, status) VALUES ($1, $2, 'bought')",
                user_id, insurance_id,
            )
            await conn.execute(
                "INSERT INTO chat_messages (user_id, role, content, metadata, channel) "
                "VALUES ($1, 'system', 'Pago completado para ' || $2, "
                "'{\"event\": \"payment_completed\", \"insurance_id\": \"" + insurance_id + "\"}', 'system')",
                user_id, insurance_id,
            )
            await conn.execute(
                "INSERT INTO conversation_pipeline (user_id, state, step, reason, metadata) "
                "VALUES ($1, 'won', 10, 'Pago completado', $2)",
                user_id, json.dumps({"insurance_id": insurance_id}),
            )
        return {"status": "completed"}

    return router
