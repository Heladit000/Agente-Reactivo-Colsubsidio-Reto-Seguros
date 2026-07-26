from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

HOMEPAGE_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Asesor Digital de Proteccion · Colsubsidio</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{
  --navy:#0B2A5B; --navy2:#123A78; --azul:#1668E3; --azul-cl:#EAF2FE;
  --oro:#FFC629; --oro-os:#E8A800;
  --verde:#12B76A; --verde-cl:#E7F8F0;
  --ink:#101828; --gris:#5A6B85; --linea:#E4EBF5;
  --blanco:#fff;
}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--blanco);color:var(--ink);
  font-family:"Segoe UI",-apple-system,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
.top{background:var(--navy);color:#fff;height:62px;display:flex;align-items:center;
  gap:16px;padding:0 34px}
.logo{display:flex;align-items:center;gap:10px}
.marca{width:30px;height:26px;position:relative;flex:0 0 auto}
.marca i{position:absolute;top:0;width:11px;height:26px;background:var(--oro);
  clip-path:polygon(0 0,62% 0,100% 50%,62% 100%,0 100%,38% 50%)}
.marca i:nth-child(1){left:0}
.marca i:nth-child(2){left:10px;opacity:.75}
.marca i:nth-child(3){left:20px;opacity:.5}
.logo b{font-size:19px;font-weight:700;letter-spacing:-.2px}
.sep{width:1px;height:22px;background:rgba(255,255,255,.28)}
.top .sub{font-size:14px;opacity:.9}
.pill{margin-left:auto;display:flex;align-items:center;gap:8px;font-size:12.5px;
  background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);
  padding:7px 15px;border-radius:22px}
.pill .dot{width:8px;height:8px;border-radius:50%;background:var(--verde);
  box-shadow:0 0 0 3px rgba(18,183,106,.25)}
.hero{background:linear-gradient(180deg,#F7FAFE 0%,#EEF4FC 100%);
  position:relative;overflow:hidden;padding:52px 34px 46px}
.hero::before,.hero::after{content:"";position:absolute;z-index:0}
.hero::before{left:-70px;bottom:-60px;width:210px;height:210px;background:var(--oro);
  opacity:.9;clip-path:polygon(0 0,100% 0,0 100%);border-radius:6px}
.hero::after{right:-40px;top:-70px;width:260px;height:260px;border-radius:34px;
  background:linear-gradient(135deg,rgba(22,104,227,.10),rgba(255,198,41,.16));
  transform:rotate(24deg)}
.heroIn{max-width:1120px;margin:0 auto;display:grid;grid-template-columns:1.05fr .95fr;
  gap:34px;align-items:center;position:relative;z-index:1}
.k{display:inline-flex;align-items:center;gap:7px;font-size:11.5px;font-weight:700;
  color:var(--azul);letter-spacing:1.3px;margin-bottom:16px}
.k::before{content:"\\2726";font-size:13px;color:var(--oro-os)}
.hero h1{font-size:47px;line-height:1.1;color:var(--navy);letter-spacing:-1.1px;
  font-weight:800;margin-bottom:18px}
.hero h1 .az{color:var(--azul);position:relative;display:inline-block}
.hero h1 .az::after{content:"";position:absolute;left:0;right:0;bottom:3px;height:7px;
  background:var(--oro);opacity:.8;border-radius:4px;z-index:-1}
.hero p{font-size:17px;line-height:1.6;color:var(--gris);max-width:440px}
.art{position:relative;height:292px}
.lienzo{position:absolute;inset:0;border-radius:26px;
  background:linear-gradient(140deg,#DCE9FB 0%,#F5E9CE 100%);
  clip-path:polygon(10% 0,100% 0,100% 88%,88% 100%,0 100%,0 12%)}
.ficha{position:absolute;background:#fff;border-radius:17px;display:flex;
  align-items:center;justify-content:center;font-size:25px;
  box-shadow:0 10px 26px rgba(11,42,91,.14)}
.f1{width:60px;height:60px;left:15%;top:13%}
.f2{width:66px;height:66px;right:15%;top:6%}
.f3{width:58px;height:58px;right:7%;top:53%}
.f4{width:56px;height:56px;left:7%;bottom:13%}
.escudo{position:absolute;left:50%;top:47%;transform:translate(-50%,-50%);
  width:96px;height:104px;background:linear-gradient(160deg,var(--azul),var(--navy));
  clip-path:polygon(50% 0,100% 19%,100% 62%,50% 100%,0 62%,0 19%);
  display:flex;align-items:center;justify-content:center;color:var(--oro);
  font-size:36px;box-shadow:0 16px 34px rgba(11,42,91,.26)}
.opts{max-width:1180px;margin:-26px auto 0;padding:0 30px;position:relative;z-index:2;
  display:grid;grid-template-columns:repeat(3,1fr);gap:16px;align-items:stretch}
.op{background:#fff;border:1px solid var(--linea);border-radius:18px;padding:22px 19px;
  display:flex;flex-direction:column;position:relative;overflow:hidden;
  box-shadow:0 12px 30px rgba(11,42,91,.07);transition:.18s}
.op:hover{transform:translateY(-3px);box-shadow:0 18px 40px rgba(11,42,91,.13)}
.op::after{content:"";position:absolute;right:-34px;bottom:-34px;width:120px;height:120px;
  border-radius:50%;opacity:.5}
.op1::after{background:var(--azul-cl)}
.op2::after{background:var(--verde-cl)}
.op3::after{background:#FFF6DF}
.op4::after{background:#EFEAFB}
.fila{display:flex;align-items:center;gap:11px;margin-bottom:15px;position:relative;z-index:1}
.ic{width:44px;height:44px;border-radius:50%;display:flex;align-items:center;
  justify-content:center;font-size:19px;flex:0 0 auto}
.ic1{background:var(--azul)}.ic2{background:var(--verde)}
.ic3{background:var(--oro)}.ic4{background:#7A5AF8}
.tag{font-size:9.2px;font-weight:800;letter-spacing:.6px;padding:5px 9px;border-radius:20px}
.tag1{background:var(--azul-cl);color:var(--azul)}
.tag2{background:var(--verde-cl);color:#0B7A47}
.tag3{background:#FFF6DF;color:#996B00}
.tag4{background:#EFEAFB;color:#5B3FD6}
.op h2{font-size:18.5px;color:var(--navy);margin-bottom:7px;position:relative;z-index:1}
.op .d{font-size:13px;color:var(--gris);line-height:1.5;flex:1;margin-bottom:16px;
  position:relative;z-index:1}
.btn{border:0;border-radius:10px;padding:12px 14px;font-size:13.8px;font-weight:700;
  cursor:pointer;font-family:inherit;width:100%;text-decoration:none;
  display:flex;align-items:center;justify-content:center;gap:9px;position:relative;z-index:1}
.btn span{transition:.18s;display:inline-block}
.op:hover .btn span{transform:translateX(3px)}
.b1{background:var(--azul);color:#fff}
.b2{background:var(--verde);color:#fff}
.b3{background:var(--oro);color:#4A3200}
.b4{background:#7A5AF8;color:#fff}
.btn:disabled{opacity:.55;cursor:default}
.form{position:relative;z-index:1}
.form input{width:100%;border:1.4px solid var(--linea);border-radius:10px;
  padding:11px 14px;font-size:14.5px;font-family:inherit;margin-bottom:10px;background:#FBFCFE}
.form input:focus{outline:0;border-color:var(--azul);background:#fff}
.chk{display:flex;gap:9px;align-items:flex-start;margin-bottom:13px}
.chk input{width:auto;margin:2px 0 0;accent-color:var(--azul)}
.chk label{font-size:11.3px;color:var(--gris);line-height:1.45}
.msg{font-size:12.4px;line-height:1.5;padding:11px 13px;border-radius:9px;
  margin-top:11px;display:none;position:relative;z-index:1}
.msg.ok{background:var(--verde-cl);color:#0B6B4A;display:block}
.msg.err{background:#FDECEE;color:#9B1C26;display:block}
.cod{font-family:ui-monospace,Consolas,monospace;font-weight:700}
.trust{max-width:1120px;margin:34px auto 0;padding:22px 34px;
  display:grid;grid-template-columns:repeat(4,1fr);gap:22px;
  border-top:1px solid var(--linea);border-bottom:1px solid var(--linea)}
.tr{display:flex;gap:12px;align-items:flex-start}
.tr .ti{width:34px;height:34px;border-radius:9px;background:var(--azul-cl);
  display:flex;align-items:center;justify-content:center;font-size:15px;flex:0 0 auto}
.tr b{display:block;font-size:13.2px;color:var(--navy);margin-bottom:3px}
.tr span{font-size:11.8px;color:var(--gris);line-height:1.45}
.aviso-demo{max-width:1120px;margin:26px auto;padding:13px 20px;background:#FFF8E8;
  border:1px solid #F2DFA8;border-radius:11px;font-size:12.4px;color:#7A5C10;
  line-height:1.55;text-align:center}
.aviso-demo b{color:#8A5D0B}
.pie{padding:8px 34px 30px;text-align:center}
.pie p{font-size:11.6px;color:var(--gris);line-height:1.65;max-width:800px;margin:0 auto}
.pie a{color:var(--azul)}
@media (max-width:1080px) and (min-width:901px){
  .opts{grid-template-columns:1fr 1fr;gap:16px}
}
@media (max-width:900px){
  .top{padding:0 18px;height:56px}
  .top .sub,.sep{display:none}
  .pill{padding:6px 12px;font-size:11.5px}
  .hero{padding:32px 20px 40px}
  .heroIn{grid-template-columns:1fr;gap:24px}
  .hero h1{font-size:31px;letter-spacing:-.6px}
  .hero p{font-size:15.5px}
  .art{height:196px;order:-1}
  .escudo{width:74px;height:80px;font-size:29px}
  .ficha{font-size:20px}
  .f1,.f4{width:48px;height:48px}
  .f2{width:52px;height:52px}
  .f3{width:46px;height:46px}
  .opts{grid-template-columns:1fr;gap:14px;padding:0 20px;margin-top:-18px}
  .op{padding:20px 18px}
  .op h2{font-size:20px}
  .op .d{font-size:13.6px}
  .btn{padding:15px 18px;font-size:15px}
  .form input{font-size:16px}
  .trust{grid-template-columns:1fr 1fr;gap:16px;padding:20px}
  .aviso-demo{margin:20px}
  .pie{padding:0 20px 26px}
}
@media (max-width:430px){ .trust{grid-template-columns:1fr} }
</style>
</head>
<body>
<div class="top">
  <div class="logo">
    <div class="marca"><i></i><i></i><i></i></div>
    <b>Colsubsidio</b>
  </div>
  <div class="sep"></div>
  <div class="sub">Asesor Digital</div>
  <div class="pill"><span class="dot"></span>Disponible 24/7</div>
</div>

<div class="hero">
  <div class="heroIn">
    <div>
      <div class="k">ASESOR DIGITAL COLSUBSIDIO</div>
      <h1>¿No sabes qué<br>seguro necesitas?<br><span class="az">Empecemos por ahi.</span></h1>
      <p>Te hago unas pocas preguntas y te digo qué te conviene proteger primero y por qué.</p>
    </div>
    <div class="art">
      <div class="lienzo"></div>
      <div class="ficha f1">🚗</div>
      <div class="ficha f2">🏠</div>
      <div class="ficha f3">❤️</div>
      <div class="ficha f4">🐾</div>
      <div class="escudo">🛡</div>
    </div>
  </div>
</div>

<div class="opts">
  <div class="op op1">
    <div class="fila"><div class="ic ic1">💬</div><div class="tag tag1">MAS RAPIDO</div></div>
    <h2>Chatea aqui</h2>
    <div class="d">Habla con el asesor digital en esta misma pantalla. Resuelve tus dudas al instante, sin dar ningun dato.</div>
    <a class="btn b1" href="/chat">Comenzar chat <span>→</span></a>
  </div>
  <div class="op op2">
    <div class="fila"><div class="ic ic2">📱</div><div class="tag tag2">SIN DAR TU NUMERO</div></div>
    <h2>Por WhatsApp</h2>
    <div class="d">Se abre WhatsApp con el mensaje listo y seguimos la conversacion por ahi, cuando quieras. <b>No te pedimos el numero:</b> nos escribes tu.</div>
    <button class="btn b2" id="btnWpp">Abrir WhatsApp <span>→</span></button>
    <div class="msg" id="msgWpp"></div>
  </div>
  <div class="op op4">
    <div class="fila"><div class="ic ic4">✉️</div><div class="tag tag4">A TU RITMO</div></div>
    <h2>Por correo</h2>
    <div class="d">Te enviamos el resumen de la asesoria para que lo leas con calma y lo consultes cuando quieras.</div>
    <div class="form">
      <input id="mail" type="email" placeholder="tunombre@correo.com" autocomplete="email">
      <div class="chk">
        <input type="checkbox" id="okMail">
        <label for="okMail">Autorizo usar mi correo <b>unicamente</b> para enviarme este resumen.</label>
      </div>
      <button class="btn b4" id="btnMail">Enviarme el resumen <span>→</span></button>
    </div>
    <div class="msg" id="msgMail"></div>
  </div>
</div>

<div class="trust">
  <div class="tr"><div class="ti">🔒</div><div>
    <b>Tu informacion esta segura</b><span>Pedimos permiso antes de guardar cualquier dato.</span></div></div>
  <div class="tr"><div class="ti">👨‍👩‍👧</div><div>
    <b>Respaldo Colsubsidio</b><span>Desde 1957 acompanando familias colombianas.</span></div></div>
  <div class="tr"><div class="ti">🕐</div><div>
    <b>Disponibilidad 24/7</b><span>Estamos aqui cuando nos necesites.</span></div></div>
  <div class="tr"><div class="ti">✨</div><div>
    <b>Recomendaciones explicables</b><span>Siempre te decimos por que te recomendamos algo.</span></div></div>
</div>

<div class="aviso-demo"><b>Demostracion de hackathon.</b> No constituye asesoria, cotizacion ni vinculacion real. Los precios provienen de fuentes publicas de Colsubsidio y las coberturas estan pendientes de validacion contractual.</div>

<div class="pie">
  <p>Colsubsidio facilita el acceso a seguros de distintas aseguradoras; la compania indicada en cada poliza asume el riesgo. El asesor te dice siempre de donde sale cada dato y, cuando algo no esta confirmado, te lo advierte en vez de inventarlo. Tratamiento de datos conforme a la Ley 1581 de 2012.</p>
</div>

<script>
const $=s=>document.querySelector(s);
function aviso(el,texto,ok){ el.className="msg "+(ok?"ok":"err"); el.innerHTML=texto; }

$("#btnWpp").onclick=async()=>{
  const b=$("#btnWpp"); b.disabled=true; b.textContent="Preparando…";
  try{
    const r=await fetch("/api/inicio/whatsapp",{method:"POST",
      headers:{"Content-Type":"application/json"},body:"{}"});
    const d=await r.json();
    if(!r.ok) throw new Error(d.error||"No se pudo generar el enlace");
    aviso($("#msgWpp"),"Tu codigo es <span class=cod>#"+d.codigo+"</span>. Va en el mensaje para retomar donde quedemos.",true);
    window.open(d.enlace,"_blank");
    b.innerHTML='Abrir de nuevo <span>→</span>';
  }catch(e){
    aviso($("#msgWpp"),e.message,false);
    b.innerHTML='Abrir WhatsApp <span>→</span>';
  }
  b.disabled=false;
};

$("#btnMail").onclick=async()=>{
  const mail=$("#mail").value.trim();
  if(!/^[^@\\s]+@[^@\\s.]+\\.[a-zA-Z]{2,}$/.test(mail)){
    aviso($("#msgMail"),"Escribe un correo valido.",false);return;}
  if(!$("#okMail").checked){
    aviso($("#msgMail"),"Necesitamos tu autorizacion para escribirte.",false);return;}
  const b=$("#btnMail"); b.disabled=true; b.textContent="Registrando…";
  try{
    const r=await fetch("/api/inicio/correo",{method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({correo:mail,consentimiento:true})});
    const d=await r.json();
    if(!r.ok) throw new Error(d.error||"No se pudo registrar");
    const nota = d.modo==="mock"
      ? "<br><span style=opacity:.75>Modo demostracion: queda registrado y no se envia ningun correo.</span>" : "";
    aviso($("#msgMail"),"Listo. Anotamos <b>"+d.correo+"</b>. "+d.mensaje+nota,true);
    b.textContent="Registrado";
  }catch(e){
    aviso($("#msgMail"),e.message,false);
    b.disabled=false; b.innerHTML='Enviarme el resumen <span>→</span>';
  }
};
</script>
</body>
</html>"""

CHAT_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Chat · Colsubsidio</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{
  --navy:#0B2A5B; --azul:#1668E3; --azul-cl:#EAF2FE; --oro:#FFC629;
  --verde:#12B76A; --ink:#101828; --gris:#5A6B85; --linea:#E4EBF5; --blanco:#fff;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Segoe UI",-apple-system,system-ui,sans-serif;background:#F7FAFE;color:var(--ink);height:100vh;display:flex;flex-direction:column}
.top{background:var(--navy);color:#fff;height:56px;display:flex;align-items:center;padding:0 24px;gap:12px;flex-shrink:0}
.top .logo{display:flex;align-items:center;gap:8px}
.marca{width:24px;height:22px;position:relative;flex:0 0 auto}
.marca i{position:absolute;top:0;width:9px;height:22px;background:var(--oro);
  clip-path:polygon(0 0,62% 0,100% 50%,62% 100%,0 100%,38% 50%)}
.marca i:nth-child(1){left:0}
.marca i:nth-child(2){left:8px;opacity:.75}
.marca i:nth-child(3){left:16px;opacity:.5}
.top b{font-size:16px;font-weight:700}
.top a{color:rgba(255,255,255,.8);text-decoration:none;font-size:13px;margin-left:auto;display:flex;align-items:center;gap:4px}
.top a:hover{color:#fff}
.chat-area{flex:1;overflow-y:auto;padding:20px 24px;max-width:800px;width:100%;margin:0 auto}
.msg-row{display:flex;margin-bottom:16px;align-items:flex-start}
.msg-row.user{justify-content:flex-end}
.msg-row.assistant{justify-content:flex-start}
.msg-bubble{max-width:72%;padding:12px 16px;border-radius:14px;font-size:14px;line-height:1.5;word-break:break-word}
.msg-row.user .msg-bubble{background:var(--azul);color:#fff;border-bottom-right-radius:4px}
.msg-row.assistant .msg-bubble{background:#fff;color:var(--ink);border:1px solid var(--linea);border-bottom-left-radius:4px;box-shadow:0 1px 3px rgba(0,0,0,.04)}
.input-area{background:#fff;border-top:1px solid var(--linea);padding:14px 24px;display:flex;gap:10px;align-items:center;flex-shrink:0}
.input-area input{flex:1;border:1.5px solid var(--linea);border-radius:10px;padding:11px 16px;font-size:14.5px;font-family:inherit;background:#FBFCFE}
.input-area input:focus{outline:0;border-color:var(--azul)}
.input-area button{background:var(--azul);color:#fff;border:0;border-radius:10px;padding:11px 20px;font-weight:700;font-size:14px;cursor:pointer;font-family:inherit}
.input-area button:hover{background:#1255C2}
.input-area button:disabled{opacity:.55;cursor:default}
.thinking{color:var(--gris);font-size:13px;padding:12px 16px;font-style:italic}
.verde-btn{background:var(--verde)!important}
.verde-btn:hover{background:#0DA35A!important}
</style>
</head>
<body>
<div class="top">
  <div class="logo"><div class="marca"><i></i><i></i><i></div><b>Colsubsidio</b></div>
  <a href="/">← Volver al inicio</a>
</div>
<div class="chat-area" id="chat"></div>
<div class="input-area">
  <input id="msg-input" placeholder="Escribe tu mensaje aqui..." onkeydown="if(event.key==='Enter')send()"/>
  <button id="send-btn" onclick="send()">Enviar</button>
</div>
<script>
let USER_ID = localStorage.getItem("chat_user_id");
const API = "/api";
let waiting = false;

async function ensureUser(){
  if(!USER_ID){
    const r = await fetch(API+"/users",{method:"POST",
      headers:{"Content-Type":"application/json"},body:"{}"});
    const d = await r.json();
    USER_ID = d.user_id;
    localStorage.setItem("chat_user_id",USER_ID);
  }
}
async function send(){
  if(waiting)return;
  const inp=document.getElementById("msg-input");
  const msg=inp.value.trim();
  if(!msg)return;
  waiting=true;
  document.getElementById("send-btn").disabled=true;
  renderMsg("user",msg);
  inp.value="";
  renderThinking();
  try{
    const r=await fetch(API+"/chat/"+USER_ID,{method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({message:msg,channel:"terminal"})});
    const d=await r.json();
    removeThinking();
    renderMsg("assistant",d.response||"Sin respuesta");
  }catch(e){
    removeThinking();
    renderMsg("assistant","Error de conexion. Intenta de nuevo.");
  }
  waiting=false;
  document.getElementById("send-btn").disabled=false;
  document.getElementById("msg-input").focus();
}
function renderMsg(role,content){
  const div=document.createElement("div");
  div.className="msg-row "+role;
  div.innerHTML='<div class="msg-bubble">'+escapeHtml(content)+'</div>';
  document.getElementById("chat").appendChild(div);
  div.scrollIntoView({behavior:"smooth"});
}
function renderThinking(){
  const div=document.createElement("div");
  div.id="thinking";
  div.className="thinking";
  div.textContent="David esta escribiendo…";
  document.getElementById("chat").appendChild(div);
  div.scrollIntoView({behavior:"smooth"});
}
function removeThinking(){
  const el=document.getElementById("thinking");
  if(el)el.remove();
}
function escapeHtml(s){
  return s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/\\n/g,"<br>");
}
ensureUser();
document.getElementById("msg-input").focus();
</script>
</body>
</html>"""


def create_homepage_router():
    router = APIRouter(tags=["homepage"])

    @router.get("/", response_class=HTMLResponse)
    async def homepage():
        return HOMEPAGE_HTML

    @router.get("/chat", response_class=HTMLResponse)
    async def chat_page():
        return CHAT_HTML

    @router.post("/api/inicio/whatsapp")
    async def inicio_whatsapp():
        import secrets
        code = secrets.token_hex(3).upper()
        full_phone = "573243689272"
        text = f"Hola David, quiero hablar sobre seguros. Codigo: #{code}"
        link = f"https://wa.me/{full_phone}?text={text.replace(' ', '%20').replace('#', '%23')}"
        return {"codigo": code, "enlace": link}

    @router.post("/api/inicio/correo")
    async def inicio_correo(request: Request):
        import httpx
        body = await request.json()
        email = body.get("correo", "")
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(
                    "http://localhost:8000/api/users",
                    json={"email": email, "channel": "email", "name": email.split("@")[0]},
                )
                if r.status_code == 200:
                    data = r.json()
                    return {"correo": email, "mensaje": "Te contactaremos pronto con tu asesoria personalizada.", "modo": "ok", "user_id": data.get("user_id")}
        except Exception:  # noqa: BLE001
            print(f"[homepage] Could not register email {email} — agent not running?")
        return {"correo": email, "mensaje": "Quedaste registrado. Pronto recibiras nuestra asesoria.", "modo": "mock", "user_id": None}

    @router.post("/api/inicio/llamada")
    async def inicio_llamada():
        return {"telefono": "3000000000", "mensaje": "Servicio no disponible en este momento.", "modo": "mock"}

    return router
