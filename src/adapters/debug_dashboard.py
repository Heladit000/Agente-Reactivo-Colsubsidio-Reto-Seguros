import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from src.db.connection import get_pool

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>David · Dashboard · Colsubsidio</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; }
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 10px; }
        ::-webkit-scrollbar-thumb:hover { background: #94a3b8; }
        .panel-transition { transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1); }
        .chat-bg { background-color: #F8FAFC; background-image: radial-gradient(#e2e8f0 1px, transparent 1px); background-size: 20px 20px; }
    </style>
</head>
<body class="bg-slate-50 text-slate-800 flex h-screen overflow-hidden antialiased">

    <aside id="sidebar" class="w-80 bg-white border-r border-slate-200 flex flex-col flex-shrink-0 z-20 shadow-[4px_0_24px_rgba(0,0,0,0.02)] sm:relative absolute inset-y-0 left-0 transform sm:translate-x-0 -translate-x-full panel-transition">
        <div class="h-16 px-5 border-b border-slate-100 flex items-center justify-between bg-white shrink-0">
            <div class="flex items-center gap-3">
                <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-amber-400 to-amber-600 flex items-center justify-center shadow-sm">
                    <svg class="w-4 h-4 text-white" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
                </div>
                <div class="flex flex-col">
                    <span class="text-sm font-bold text-slate-900 leading-tight">David</span>
                    <span class="text-[11px] text-slate-500 font-medium">Dashboard Colsubsidio</span>
                </div>
            </div>
            <button onclick="toggleSidebar()" class="sm:hidden p-2 text-slate-400 hover:text-slate-600 rounded-md">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
            </button>
        </div>
        <div class="p-4 border-b border-slate-100 bg-white shrink-0">
            <button onclick="openModal()" class="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-amber-400 hover:bg-amber-500 text-amber-950 text-sm font-bold rounded-xl shadow-[0_4px_12px_rgba(251,191,36,0.25)] transition-all transform hover:-translate-y-0.5">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6v6m0 0v6m0-6h6m-6 0H6"></path></svg>
                Nueva Campaña
            </button>
        </div>
        <div class="flex items-center justify-between px-4 py-3 bg-slate-50/50 border-b border-slate-100 shrink-0">
            <div class="text-center flex-1"><span id="s-users" class="block text-lg font-bold text-blue-900">0</span><span class="text-[10px] uppercase tracking-wide text-slate-500 font-semibold">Usuarios</span></div>
            <div class="w-px h-8 bg-slate-200"></div>
            <div class="text-center flex-1"><span id="s-msgs" class="block text-lg font-bold text-blue-900">0</span><span class="text-[10px] uppercase tracking-wide text-slate-500 font-semibold">Mensajes</span></div>
            <div class="w-px h-8 bg-slate-200"></div>
            <div class="text-center flex-1"><span id="s-conv" class="block text-lg font-bold text-blue-900">0</span><span class="text-[10px] uppercase tracking-wide text-slate-500 font-semibold">Convers.</span></div>
        </div>
        <div id="pending-questions" class="hidden flex-shrink-0 border-b border-slate-100 bg-amber-50/50 p-4 max-h-48 overflow-y-auto">
            <h3 class="text-xs font-bold text-amber-700 mb-3 flex items-center gap-1.5 uppercase tracking-wide">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
                Preguntas Pendientes
            </h3>
            <div id="pq-list" class="space-y-2"></div>
        </div>
        <div class="flex-1 overflow-y-auto" id="user-list"></div>
    </aside>

    <main class="flex-1 flex flex-col min-w-0 bg-white relative z-10 shadow-[-4px_0_24px_rgba(0,0,0,0.02)]">
        <header class="h-16 px-4 sm:px-6 border-b border-slate-200 flex justify-between items-center bg-white shrink-0">
            <div class="flex items-center gap-3">
                <button onclick="toggleSidebar()" class="sm:hidden p-2 text-slate-400 hover:text-slate-600 rounded-md">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"></path></svg>
                </button>
                <h2 id="title" class="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
                    Selecciona un usuario
                </h2>
            </div>
            <div class="flex items-center gap-2">
                <button onclick="toggleInfo()" class="p-2 text-slate-400 hover:text-blue-600 hover:bg-blue-50 rounded-md transition-colors" title="Ver Info del Cliente">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
                </button>
            </div>
        </header>
        <div id="convo" class="flex-1 overflow-y-auto p-4 sm:p-6 flex flex-col gap-5 chat-bg">
            <div class="flex-1 flex flex-col items-center justify-center text-slate-400">
                <svg class="w-12 h-12 mb-3 opacity-20" fill="currentColor" viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/></svg>
                <p class="text-sm">Selecciona un usuario para ver la conversación</p>
            </div>
        </div>
        <footer class="bg-white border-t border-slate-200 p-4 shrink-0 shadow-[0_-4px_24px_rgba(0,0,0,0.02)] z-10">
            <div class="flex items-center gap-2 mb-3 px-1">
                <span class="flex w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
                <span class="text-[10px] font-medium text-slate-400 uppercase tracking-wider">Sync act. (15s)</span>
            </div>
            <div class="flex items-center gap-3">
                <button id="mtog" onclick="toggleManual()" class="w-10 h-10 flex items-center justify-center rounded-xl bg-slate-100 text-slate-500 hover:bg-slate-200 hover:text-slate-700 transition-colors shadow-inner" title="Modo Manual">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"></path></svg>
                </button>
                <div class="flex-1 relative">
                    <input id="minput" disabled placeholder="Escribe como David..." onkeydown="if(event.key==='Enter')sendManual()" class="w-full bg-slate-50 border border-slate-200 text-slate-800 text-sm rounded-xl px-4 py-3 outline-none focus:bg-white focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 disabled:bg-slate-100 disabled:text-slate-400 disabled:cursor-not-allowed transition-all">
                </div>
                <button id="mbtn" disabled onclick="sendManual()" class="h-10 px-5 bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white text-sm font-semibold rounded-xl shadow-sm transition-colors flex items-center gap-2">
                    <span class="hidden sm:inline">Enviar</span>
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"></path></svg>
                </button>
            </div>
        </footer>
    </main>

    <aside id="info" class="w-80 bg-white border-l border-slate-200 flex flex-col flex-shrink-0 z-20 xl:relative absolute inset-y-0 right-0 transform translate-x-full xl:translate-x-0 panel-transition shadow-[-4px_0_24px_rgba(0,0,0,0.02)]">
        <div class="h-16 px-5 border-b border-slate-100 flex items-center justify-between bg-white shrink-0 sticky top-0">
            <h3 class="font-bold text-slate-900 text-sm">Detalles del Cliente</h3>
            <button onclick="toggleInfo()" class="xl:hidden p-2 text-slate-400 hover:text-slate-600 rounded-md">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
            </button>
        </div>
        <div id="info-inner" class="p-5 space-y-6 overflow-y-auto">
            <div class="text-center text-slate-400 text-sm mt-10">Selecciona un usuario</div>
        </div>
    </aside>

    <div id="modal" class="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 hidden items-center justify-center p-4 opacity-0 transition-opacity duration-300">
        <div class="bg-white rounded-2xl w-full max-w-5xl shadow-2xl flex flex-col max-h-[90vh] h-[800px] transform scale-95 transition-transform duration-300 overflow-hidden" id="modal-content">
            <div class="px-6 py-4 border-b border-slate-100 flex justify-between items-center bg-white shrink-0 z-10 shadow-sm">
                <h3 class="text-lg font-bold text-slate-900 flex items-center gap-3">
                    <div class="w-10 h-10 rounded-xl bg-amber-100 flex items-center justify-center text-amber-600 shadow-inner">
                        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5.882V19.24a1.76 1.76 0 01-3.417.592l-2.147-6.15M18 13a3 3 0 100-6M5.436 13.683A4.001 4.001 0 017 6h1.832c4.1 0 7.625-1.234 9.168-3v14c-1.543-1.766-5.067-3-9.168-3H7a3.988 3.988 0 01-1.564-.317z"></path></svg>
                    </div>
                    <div>Nueva Campaña Saliente<span class="block text-[11px] text-slate-500 font-medium mt-0.5">Generación de prospectos impulsado por IA</span></div>
                </h3>
                <button onclick="closeModal()" class="text-slate-400 hover:text-slate-700 bg-slate-50 hover:bg-slate-100 p-2.5 rounded-xl transition-colors">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
                </button>
            </div>
            <div class="flex flex-col md:flex-row flex-1 min-h-0">
                <div class="w-full md:w-5/12 bg-white border-r border-slate-200 flex flex-col relative z-0">
                    <div class="p-6 overflow-y-auto space-y-6 flex-1">
                        <div class="bg-blue-50 border border-blue-100 text-blue-800 px-4 py-3 rounded-xl text-xs leading-relaxed flex items-start gap-3">
                            <svg class="w-5 h-5 mt-0.5 shrink-0 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
                            <span>Proporcione un contexto claro en el perfil para que la IA genere un mensaje altamente personalizado y persuasivo.</span>
                        </div>
                        <div class="space-y-4">
                            <div><label class="block text-xs font-bold text-slate-700 mb-1.5 uppercase tracking-wide">Nombre Completo</label><input id="c-name" placeholder="Ej: Nicolás Prieto" class="w-full bg-slate-50 border border-slate-200 text-slate-800 text-sm rounded-xl px-4 py-3 outline-none focus:bg-white focus:border-blue-500 focus:ring-4 focus:ring-blue-500/10 transition-all"></div>
                            <div class="grid grid-cols-2 gap-4">
                                <div><label id="lbl-phone" class="block text-xs font-bold text-slate-700 mb-1.5 uppercase tracking-wide">Teléfono *</label><input id="c-phone" placeholder="+57 300 123 4567" class="w-full bg-slate-50 border border-slate-200 text-slate-800 text-sm rounded-xl px-4 py-3 outline-none focus:bg-white focus:border-blue-500 focus:ring-4 focus:ring-blue-500/10 transition-all"></div>
                                <div><label id="lbl-email" class="block text-xs font-bold text-slate-700 mb-1.5 uppercase tracking-wide">Email</label><input id="c-email" placeholder="correo@ejemplo.com" class="w-full bg-slate-50 border border-slate-200 text-slate-800 text-sm rounded-xl px-4 py-3 outline-none focus:bg-white focus:border-blue-500 focus:ring-4 focus:ring-blue-500/10 transition-all"></div>
                            </div>
                            <div><label class="block text-xs font-bold text-slate-700 mb-1.5 uppercase tracking-wide">Perfil del Prospecto *</label><textarea id="c-profile" rows="5" placeholder="Ej: 28 años, motociclista, trabaja remoto, vive en estrato 4. Interesado en asegurar su moto y salud." class="w-full bg-slate-50 border border-slate-200 text-slate-800 text-sm rounded-xl px-4 py-3 outline-none focus:bg-white focus:border-blue-500 focus:ring-4 focus:ring-blue-500/10 transition-all resize-none"></textarea></div>
                            <div>
                                <label class="block text-xs font-bold text-slate-700 mb-1.5 uppercase tracking-wide">Canal de Envío</label>
                                <div class="relative">
                                    <select id="c-channel" onchange="updateLabels()" class="w-full bg-slate-50 border border-slate-200 text-slate-800 text-sm rounded-xl px-4 py-3 outline-none focus:bg-white focus:border-blue-500 focus:ring-4 focus:ring-blue-500/10 transition-all appearance-none cursor-pointer">
                                        <option value="whatsapp">WhatsApp</option><option value="email">Correo Electrónico</option>
                                    </select>
                                    <svg class="w-4 h-4 absolute right-4 top-3.5 text-slate-400 pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"></path></svg>
                                </div>
                            </div>
                        </div>
                    </div>
                    <div class="p-6 border-t border-slate-100 bg-white shrink-0">
                        <button onclick="startCampaign()" class="w-full py-4 px-4 bg-slate-900 hover:bg-black text-white text-sm font-bold rounded-xl shadow-lg shadow-slate-900/20 transition-all transform hover:-translate-y-0.5 flex items-center justify-center gap-2 group">
                            Generar Mensaje Mágico
                            <svg class="w-5 h-5 text-amber-400 group-hover:rotate-12 transition-transform" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M11.3 1.046A1 1 0 0112 2v5h4a1 1 0 01.82 1.573l-7 10A1 1 0 018 18v-5H4a1 1 0 01-.82-1.573l7-10a1 1 0 011.12-.38z" clip-rule="evenodd"></path></svg>
                        </button>
                    </div>
                </div>
                <div class="w-full md:w-7/12 bg-slate-50/80 border-l border-white shadow-[inset_1px_0_4px_rgba(0,0,0,0.02)] p-6 md:p-8 flex flex-col relative overflow-y-auto" id="cmp-result">
                    <div class="m-auto flex flex-col items-center justify-center text-slate-400 text-center max-w-sm h-full">
                        <div class="w-20 h-20 bg-white rounded-2xl flex items-center justify-center shadow-[0_8px_24px_rgba(0,0,0,0.04)] border border-slate-100 mb-6 rotate-3 hover:rotate-0 transition-transform">
                            <svg class="w-10 h-10 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z"></path></svg>
                        </div>
                        <h4 class="text-lg font-bold text-slate-700 mb-2">Lienzo de IA</h4>
                        <p class="text-sm text-slate-500 leading-relaxed">Completa el formulario y haz clic en generar. El mensaje optimizado aparecerá aquí para tu revisión antes de enviarlo.</p>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        const API='/api/debug';let sel=null,manualOn=false,selChannel='terminal';
        function toggleSidebar(){document.getElementById('sidebar').classList.toggle('-translate-x-full')}
        function toggleInfo(){document.getElementById('info').classList.toggle('translate-x-full')}
        function $(id){return document.getElementById(id)}
        function esc(s){return s?s.toString().replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\n/g,'<br>'):''}
        function escAttr(s){return s?s.toString().replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/'/g,'&#39;').replace(/</g,'&lt;').replace(/>/g,'&gt;'):''}
        async function get(url){try{const r=await fetch(url);return r.ok?r.json():null}catch(e){return null}}
        function ago(iso){if(!iso)return'--';const d=(Date.now()-new Date(iso).getTime())/1000;if(d<60)return'ahora';if(d<3600)return Math.floor(d/60)+'m';if(d<86400)return Math.floor(d/3600)+'h';return Math.floor(d/86400)+'d'}
        function profSummary(p){if(!p||!Object.keys(p).length)return'';const m={age:'edad',has_car:'carro',has_pets:'mascotas',has_children:'hijos',is_homeowner:'casa',is_employed:'empleado'};const a=[];for(const[k,v]of Object.entries(p)){const l=m[k]||k;if(typeof v==='boolean')a.push(l+':'+(v?'si':'no'));else if(typeof v==='number')a.push(l+':'+v);else if(typeof v==='string'&&v.length<25)a.push(l+':'+v);if(a.length>=4)break}return a.join(' • ')}
        function getBadgeStyles(type,val){const base="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider";const styles={whatsapp:"bg-emerald-100 text-emerald-700",email:"bg-purple-100 text-purple-700",terminal:"bg-slate-100 text-slate-700",won:"bg-teal-100 text-teal-700",declined:"bg-rose-100 text-rose-700",abandoned:"bg-amber-100 text-amber-800",new:"bg-blue-100 text-blue-700",discovery:"bg-indigo-100 text-indigo-700",negotiating:"bg-fuchsia-100 text-fuchsia-700"};return base+' '+(styles[val]||styles[type]||'bg-slate-100 text-slate-700')}
        function chBadge(ch){return'<span class="'+getBadgeStyles('channel',ch)+'">'+ch+'</span>'}
        function plBadge(st){return'<span class="'+getBadgeStyles('pipeline',st)+'">'+st+'</span>'}

        async function loadUsers(){const d=await get(API+'/users');const c=$('user-list');if(!d||!d.users){c.innerHTML='<div class="p-4 text-slate-400 text-sm">No hay usuarios aún</div>';return}let h='';for(const u of d.users){const nm=u.name||u.phone_number||u.email||u.id.slice(0,8);const isActive=sel===u.id;h+='<div class="p-4 border-b border-slate-100 cursor-pointer transition-colors '+(isActive?'bg-blue-50 border-l-4 border-l-blue-600':'hover:bg-slate-50 border-l-4 border-l-transparent')+'" onclick="pick(\''+u.id+'\',\''+escAttr(nm)+'\',\''+(u.pipeline_state||'new')+'\',\''+(u.last_channel||'terminal')+'\')"><div class="flex justify-between items-start mb-1"><span class="font-semibold text-slate-900 text-sm truncate">'+esc(nm)+'</span><span class="text-[10px] text-slate-400 whitespace-nowrap">'+ago(u.last_active_at)+'</span></div><div class="flex items-center gap-1.5 mt-2 flex-wrap">'+chBadge(u.last_channel||'terminal')+' '+plBadge(u.pipeline_state||'new')+' <span class="text-[10px] text-slate-400 ml-auto">msgs:'+u.msg_count+'</span></div>'+(u.profile_info?'<div class="text-[10px] text-slate-500 mt-2 truncate">'+profSummary(u.profile_info)+'</div>':'')+'</div>'}c.innerHTML=h;if(d.stats){$('s-users').textContent=d.stats.total_users;$('s-msgs').textContent=d.stats.total_messages;$('s-conv').textContent=d.stats.total_conversions}}

        async function pick(uid,name,pst,ch){sel=uid;selChannel=ch||'terminal';$('title').innerHTML=esc(name)+' <span class="flex w-2 h-2 rounded-full bg-emerald-500 shadow-[0_0_0_2px_rgba(16,185,129,0.2)]"></span>';if(window.innerWidth<640)toggleSidebar();loadUsers();loadInfo(uid);await loadConvo(uid)}

        async function loadConvo(uid){const d=await get(API+'/conversations/'+uid);const c=$('convo');if(!d||!d.messages||!d.messages.length){c.innerHTML='<div class="flex-1 flex flex-col items-center justify-center text-slate-400"><svg class="w-12 h-12 mb-3 opacity-20" fill="currentColor" viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/></svg><p class="text-sm">Sin mensajes</p></div>';return}let h='';const ch=selChannel||'terminal';const filtered=d.messages.filter(function(m){return m.channel===ch||!m.channel||m.channel==='system'||m.role==='tool'});if(!filtered.length){c.innerHTML='<div class="flex-1 flex flex-col items-center justify-center text-slate-400"><svg class="w-12 h-12 mb-3 opacity-20" fill="currentColor" viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/></svg><p class="text-sm">Sin mensajes en '+ch+'</p></div>';return}for(const m of filtered){const t=new Date(m.created_at).toLocaleTimeString('es-CO',{hour:'2-digit',minute:'2-digit'});if(m.role==='user'){h+='<div class="flex w-full justify-start"><div class="max-w-[85%] sm:max-w-[70%] bg-white border border-slate-200 text-slate-800 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm"><div class="text-sm whitespace-pre-wrap leading-relaxed">'+esc(m.content)+'</div><div class="text-[10px] text-slate-400 mt-1 flex justify-end">'+t+'</div></div></div>'}else if(m.role==='assistant'){h+='<div class="flex w-full justify-end"><div class="max-w-[85%] sm:max-w-[70%] bg-blue-600 text-white rounded-2xl rounded-tr-sm px-4 py-3 shadow-md shadow-blue-900/10"><div class="text-sm whitespace-pre-wrap leading-relaxed">'+esc(m.content)+'</div><div class="text-[10px] text-blue-200 mt-1 flex justify-end">'+t+(m.metadata&&m.metadata.tool_name?' · 🔧 '+m.metadata.tool_name:'')+'</div></div></div>'}else{h+='<div class="flex w-full justify-center"><div class="bg-slate-100 text-slate-500 rounded-lg px-3 py-1.5 text-[11px] max-w-full border border-dashed border-slate-300 font-mono whitespace-pre-wrap text-center">🔧 '+esc(m.content)+'</div></div>'}}c.innerHTML=h;c.scrollTop=c.scrollHeight}

        async function loadInfo(uid){const c=$('info-inner');const d=await get(API+'/user-info/'+uid);if(!d){c.innerHTML='<div class="text-center text-slate-400 text-sm mt-10">Error cargando</div>';return}let h='';if(d.user){h+='<div><h4 class="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-3">Contacto</h4><div class="bg-slate-50 p-4 rounded-xl border border-slate-100 space-y-2">'+(d.user.name?'<div class="font-bold text-slate-900 text-sm mb-2">'+esc(d.user.name)+'</div>':'')+(d.user.phone_number?'<div class="flex items-center gap-2 text-xs text-slate-600"><svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z"></path></svg> '+esc(d.user.phone_number)+'</div>':'')+(d.user.email?'<div class="flex items-center gap-2 text-xs text-slate-600"><svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"></path></svg> '+esc(d.user.email)+'</div>':'')+'<div class="flex items-center gap-2 text-xs text-slate-500 pt-2 border-t border-slate-200/60"><span class="w-2 h-2 rounded-full bg-emerald-500"></span> Activo: '+ago(d.user.last_active_at)+'</div></div></div>'}
        if(d.profile&&Object.keys(d.profile).length){h+='<div><h4 class="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-3">Perfil</h4><div class="bg-white border border-slate-100 rounded-xl overflow-hidden shadow-sm"><table class="w-full text-xs text-left"><tbody class="divide-y divide-slate-100">';const m={age:'Edad',has_car:'Vehículo',has_pets:'Mascotas',has_children:'Hijos',is_homeowner:'Vivienda',is_employed:'Empleo',location:'Ubicación',budget_range:'Presupuesto'};for(const[k,v]of Object.entries(d.profile)){const l=m[k]||k;let disp=v;if(typeof v==='boolean')disp=v?'<span class="text-emerald-600 font-semibold">Sí</span>':'<span class="text-slate-400">No</span>';h+='<tr class="hover:bg-slate-50"><td class="py-2 px-3 font-medium text-slate-500 bg-slate-50/50 w-1/3">'+l+'</td><td class="py-2 px-3 text-slate-800 font-medium">'+disp+'</td></tr>'}h+='</tbody></table></div></div>'}
        if(d.pipeline&&d.pipeline.length){h+='<div><h4 class="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-3">Pipeline</h4><div class="space-y-3 pl-2 border-l-2 border-indigo-100">';for(const p of d.pipeline.slice(0,5)){h+='<div class="relative pl-4"><span class="absolute -left-[5px] top-1.5 w-2 h-2 rounded-full bg-indigo-400 shadow-[0_0_0_2px_#fff]"></span><div class="flex items-center justify-between mb-1">'+plBadge(p.state)+'<span class="text-[10px] text-slate-400">'+ago(p.created_at)+'</span></div>'+(p.reason?'<p class="text-[11px] text-slate-600 bg-slate-50 p-2 rounded mt-1 border border-slate-100">'+esc(p.reason)+'</p>':'')+'</div>'}h+='</div></div>'}
        if(d.conversions&&d.conversions.length){h+='<div><h4 class="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-3">Conversiones</h4><div class="space-y-2">';for(const c of d.conversions){const b=c.status==='bought'?'<span class="text-emerald-600">✅ Comprado</span>':'<span class="text-rose-600">❌ Rechazado</span>';h+='<div class="bg-slate-50 p-3 rounded-xl border border-slate-100"><div class="text-xs font-semibold text-slate-700">'+b+' '+esc(c.insurance_id)+'</div><div class="text-[10px] text-slate-400 mt-1">'+ago(c.created_at)+'</div></div>'}h+='</div></div>'}
        c.innerHTML=h||'<div class="text-center text-slate-400 text-sm mt-10">Sin datos</div>'}

        async function loadPQ(){const d=await get(API+'/pending-questions');const p=$('pending-questions');const l=$('pq-list');if(!d||!d.questions||!d.questions.length){p.classList.add('hidden');return}p.classList.remove('hidden');let h='';for(const q of d.questions){const nm=q.name||q.phone_number||q.user_id.slice(0,8);h+='<div class="bg-white rounded-lg p-3 shadow-sm border border-amber-100/50"><div class="text-xs font-semibold text-slate-800 mb-1 leading-snug">'+esc(q.question)+'</div><div class="text-[10px] text-slate-400 mb-2 flex items-center justify-between"><span>'+esc(nm)+'</span><span>'+ago(q.created_at)+'</span></div><div class="flex gap-2 mt-2"><input data-qid="'+q.id+'" data-uid="'+q.user_id+'" placeholder="Respuesta breve..." class="flex-1 bg-slate-50 border border-slate-200 rounded px-2 py-1 text-xs outline-none focus:border-amber-400 focus:bg-white"><button onclick="answerPQ(this)" data-qid="'+q.id+'" data-uid="'+q.user_id+'" class="px-3 py-1 bg-amber-100 hover:bg-amber-200 text-amber-800 text-xs font-semibold rounded transition-colors">Enviar</button></div></div>'}l.innerHTML=h}
        function answerPQ(btn){const inp=btn.parentElement.querySelector('input');btn.innerHTML='...';fetch(API+'/resume-conversation/'+btn.dataset.uid,{method:'POST'}).then(()=>{loadPQ();loadUsers()})}

        function toggleManual(){manualOn=!manualOn;const tog=$('mtog'),inp=$('minput'),btn=$('mbtn');if(manualOn){tog.classList.replace('bg-slate-100','bg-blue-600');tog.classList.replace('text-slate-500','text-white');inp.disabled=false;btn.disabled=false;inp.focus()}else{tog.classList.replace('bg-blue-600','bg-slate-100');tog.classList.replace('text-white','text-slate-500');inp.disabled=true;btn.disabled=true;inp.value=''}}

        async function sendManual(){if(!sel)return;const m=$('minput').value.trim();if(!m)return;const ch=selChannel||'terminal';$('minput').disabled=true;$('mbtn').disabled=true;$('mbtn').innerHTML='<svg class="animate-spin w-4 h-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>';await fetch(API+'/manual-send/'+sel,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:m,channel:ch.toLowerCase()})});$('minput').value='';$('minput').disabled=false;$('mbtn').disabled=false;$('mbtn').innerHTML='<span class="hidden sm:inline">Enviar</span><svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"></path></svg>';$('minput').focus();loadConvo(sel)}

        function openModal(){const modal=$('modal'),content=$('modal-content');resetCmpResult();modal.classList.remove('hidden');modal.classList.add('flex');setTimeout(()=>{modal.classList.remove('opacity-0');content.classList.remove('scale-95')},10)}
        function closeModal(){const modal=$('modal'),content=$('modal-content');modal.classList.add('opacity-0');content.classList.add('scale-95');setTimeout(()=>{modal.classList.add('hidden');modal.classList.remove('flex')},300)}
        function resetCmpResult(){$('cmp-result').innerHTML='<div class="m-auto flex flex-col items-center justify-center text-slate-400 text-center max-w-sm h-full"><div class="w-20 h-20 bg-white rounded-2xl flex items-center justify-center shadow-[0_8px_24px_rgba(0,0,0,0.04)] border border-slate-100 mb-6 rotate-3 hover:rotate-0 transition-transform"><svg class="w-10 h-10 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z"></path></svg></div><h4 class="text-lg font-bold text-slate-700 mb-2">Lienzo de IA</h4><p class="text-sm text-slate-500 leading-relaxed">Completa el formulario y haz clic en generar. El mensaje optimizado aparecerá aquí para tu revisión antes de enviarlo.</p></div>'}
        function updateLabels(){const ch=$('c-channel').value;$('lbl-phone').textContent=ch==='whatsapp'?'Teléfono *':'Teléfono';$('lbl-email').textContent=ch==='email'?'Email *':'Email'}

        async function startCampaign(){const r=$('cmp-result');const ch=$('c-channel').value;const name=$('c-name').value.trim()||null;const phone=$('c-phone').value.trim()||null;const email=$('c-email').value.trim()||null;const profile=$('c-profile').value.trim();if(!profile){r.innerHTML='<div class="m-auto flex items-center gap-2 text-rose-600 font-bold bg-rose-50 px-5 py-3 rounded-xl border border-rose-100">❌ Ingrese el perfil del usuario</div>';return}if(ch==='whatsapp'&&!phone){r.innerHTML='<div class="m-auto flex items-center gap-2 text-rose-600 font-bold bg-rose-50 px-5 py-3 rounded-xl border border-rose-100">❌ Teléfono requerido</div>';return}if(ch==='email'&&!email){r.innerHTML='<div class="m-auto flex items-center gap-2 text-rose-600 font-bold bg-rose-50 px-5 py-3 rounded-xl border border-rose-100">❌ Email requerido</div>';return}r.innerHTML='<div class="m-auto flex flex-col items-center gap-5 text-blue-600 font-semibold"><svg class="animate-spin w-12 h-12" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg><span class="animate-pulse text-base">Analizando perfil y redactando mensaje...</span></div>';try{const resp=await fetch('/api/branding-conversation',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({channel:ch,profile_text:profile,name,phone,email})});const d=await resp.json();if(!d.message){r.innerHTML='<div class="m-auto flex items-center gap-2 text-rose-600 font-bold bg-rose-50 px-5 py-3 rounded-xl border border-rose-100">❌ Error generando mensaje</div>';return}const to=ch==='email'?email:phone;window._cd={channel:ch,recipient:to,message:d.message};r.innerHTML='<div class="h-full flex flex-col bg-white rounded-2xl shadow-[0_8px_30px_rgb(0,0,0,0.04)] border border-slate-100 overflow-hidden"><div class="bg-gradient-to-r from-emerald-500 to-teal-500 px-6 py-4 flex items-center justify-between shrink-0"><div class="font-bold text-white flex items-center gap-2"><svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>Mensaje Listo</div><span class="text-[10px] font-bold px-2.5 py-1 bg-white/20 text-white rounded-md uppercase tracking-wider backdrop-blur-sm">'+ch+'</span></div><div class="flex-1 p-6 md:p-8 text-slate-700 text-[15px] leading-relaxed whitespace-pre-wrap overflow-y-auto selection:bg-emerald-100 selection:text-emerald-900">'+esc(d.message)+'</div><div class="p-6 border-t border-slate-100 bg-slate-50 shrink-0"><button onclick="sendCampaign()" class="w-full py-4 px-6 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-xl shadow-lg shadow-blue-900/20 transition-all transform hover:-translate-y-0.5 text-base flex items-center justify-center gap-3">Enviar Mensaje vía '+ch.charAt(0).toUpperCase()+ch.slice(1)+'<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"></path></svg></button><div id="send-status" class="mt-3 text-center text-sm font-medium h-5"></div></div></div>'}catch(e){r.innerHTML='<div class="m-auto flex items-center gap-2 text-rose-600 font-bold bg-rose-50 px-5 py-3 rounded-xl border border-rose-100">❌ Error de conexión con el agente</div>'}}

        async function sendCampaign(){const d=window._cd;if(!d)return;const s=$('send-status');s.innerHTML='<span class="text-slate-500 font-medium">Enviando mensaje...</span>';try{const port=d.channel==='email'?8002:8001;const resp=await fetch('http://localhost:'+port+'/send',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({recipient:d.recipient,message:d.message})});const r=await resp.json();if(r.status==='sent'||r.status==='faked'){s.innerHTML='<span class="text-emerald-700 font-bold">✅ Enviado exitosamente ('+r.status+')</span>'}else{s.innerHTML='<span class="text-rose-600 font-bold">❌ Error: '+r.status+'</span> <button onclick="sendCampaign()" class="ml-2 px-3 py-1 bg-amber-400 text-xs font-bold rounded-lg">Reintentar</button>'}}catch(e){s.innerHTML='<span class="text-rose-600 font-bold">❌ Servicio no disponible</span> <button onclick="sendCampaign()" class="ml-2 px-3 py-1 bg-amber-400 text-xs font-bold rounded-lg">Reintentar</button>'}}

        loadUsers();loadPQ();setInterval(loadUsers,15000);setInterval(loadPQ,10000)
    </script>
</body>
</html>"""

def create_debug_router():
    router = APIRouter(prefix="/dashboard", tags=["dashboard"])

    @router.get("", response_class=HTMLResponse)
    async def debug_page():
        return DASHBOARD_HTML

    return router


def create_debug_api_router():
    router = APIRouter(prefix="/api/debug", tags=["debug-api"])

    async def get_pool_dep():
        return await get_pool()

    @router.get("/users")
    async def list_users(pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT u.id, u.name, u.phone_number, u.email, u.last_active_at,
                       up.profile,
                       COALESCE(
                       (SELECT channel FROM chat_messages WHERE user_id = u.id ORDER BY created_at DESC LIMIT 1),
                       CASE WHEN u.phone_number IS NOT NULL AND u.phone_number != '' THEN 'whatsapp'
                            WHEN u.email IS NOT NULL AND u.email != '' THEN 'email'
                            ELSE 'terminal' END
                       ) as last_channel,
                       (SELECT COUNT(*) FROM chat_messages WHERE user_id = u.id) as msg_count,
                       (SELECT state FROM conversation_pipeline WHERE user_id = u.id ORDER BY created_at DESC LIMIT 1) as pipeline_state
                FROM users u LEFT JOIN user_profiles up ON u.id = up.user_id
                ORDER BY u.last_active_at DESC NULLS LAST LIMIT 100
            """)
            users = []
            for r in rows:
                p = r["profile"]
                users.append({
                    "id": str(r["id"]), "name": r["name"], "phone_number": r["phone_number"],
                    "email": r["email"], "last_active_at": str(r["last_active_at"]) if r["last_active_at"] else None,
                    "profile_info": json.loads(p) if isinstance(p, str) else p,
                    "last_channel": r["last_channel"], "msg_count": r["msg_count"],
                    "pipeline_state": r["pipeline_state"] or "new",
                })
            stats = await conn.fetchrow("SELECT (SELECT COUNT(*) FROM users) as total_users, (SELECT COUNT(*) FROM chat_messages) as total_messages, (SELECT COUNT(*) FROM conversions) as total_conversions")
            return {"users": users, "stats": {"total_users": stats["total_users"], "total_messages": stats["total_messages"], "total_conversions": stats["total_conversions"]}}

    @router.get("/conversations/{user_id}")
    async def get_conversation(user_id: str, pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT role, content, channel, created_at, metadata FROM chat_messages WHERE user_id = $1 ORDER BY created_at ASC LIMIT 200", user_id)
            return {"messages": [{"role": r["role"], "content": r["content"], "channel": r["channel"] or "terminal", "created_at": str(r["created_at"]), "metadata": (json.loads(r["metadata"]) if isinstance(r["metadata"], str) else r["metadata"] or {})} for r in rows]}

    @router.get("/user-info/{user_id}")
    async def get_user_info(user_id: str, pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            u = await conn.fetchrow("SELECT id, name, phone_number, email, last_active_at, created_at FROM users WHERE id = $1", user_id)
            pr = await conn.fetchrow("SELECT profile, binnacle FROM user_profiles WHERE user_id = $1", user_id)
            pl = await conn.fetch("SELECT state, step, reason, metadata, created_at FROM conversation_pipeline WHERE user_id = $1 ORDER BY created_at DESC LIMIT 20", user_id)
            cv = await conn.fetch("SELECT insurance_id, status, created_at FROM conversions WHERE user_id = $1 ORDER BY created_at DESC", user_id)
            return {
                "user": {"id": str(u["id"]), "name": u["name"], "phone_number": u["phone_number"], "email": u["email"], "last_active_at": str(u["last_active_at"]) if u["last_active_at"] else None, "created_at": str(u["created_at"])} if u else None,
                "profile": (json.loads(pr["profile"]) if isinstance(pr["profile"], str) else pr["profile"] or {}) if pr else {},
                "binnacle": (json.loads(pr["binnacle"]) if isinstance(pr["binnacle"], str) else pr["binnacle"] or []) if pr else [],
                "pipeline": [{"state": p["state"], "step": p["step"], "reason": p["reason"] or "", "metadata": (json.loads(p["metadata"]) if isinstance(p["metadata"], str) else p["metadata"] or {}), "created_at": str(p["created_at"])} for p in pl],
                "conversions": [{"insurance_id": c["insurance_id"], "status": c["status"], "created_at": str(c["created_at"])} for c in cv],
            }

    @router.get("/pending-questions")
    async def list_pending_questions(pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT aq.id, aq.user_id, u.phone_number, u.name, aq.question, aq.conversation_message, aq.status, aq.answer, aq.answered_by, aq.created_at FROM agent_questions aq JOIN users u ON aq.user_id = u.id WHERE aq.status = 'pending' ORDER BY aq.created_at ASC LIMIT 50")
            return {"questions": [{"id": str(r["id"]), "user_id": str(r["user_id"]), "phone_number": r["phone_number"], "name": r["name"], "question": r["question"], "conversation_message": r["conversation_message"], "status": r["status"], "answer": r["answer"], "answered_by": r["answered_by"], "created_at": str(r["created_at"])} for r in rows]}

    @router.post("/resume-conversation/{user_id}")
    async def resume_conversation(user_id: str, pool=Depends(get_pool_dep)):  # noqa: B008
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT id, conversation_message, question, answer FROM agent_questions WHERE user_id = $1 AND status = 'answered' ORDER BY created_at DESC LIMIT 1", user_id)
            if not row: return {"error": "no answered questions"}
            await conn.execute("UPDATE agent_questions SET status = 'dismissed' WHERE id = $1", row["id"])
            await conn.execute("INSERT INTO conversation_pipeline (user_id, state, step, reason) VALUES ($1, 'follow_up', 0, 'Operador respondió: ' || $2)", user_id, (row["answer"] or "")[:200])
        from src.db.connection import get_pool as gp
        from src.llm.client import LLMClient
        from src.mock_api.client import MockAPIClient
        from src.services.chat_service import ChatService
        p = await gp()
        svc = ChatService(p, LLMClient(), MockAPIClient())
        info = f"[INFO DEL OPERADOR]: {row['answer']}\n\nContexto: {row['conversation_message'] or row['question']}\n\nResponde al usuario de forma natural."
        resp = await svc.process_message(user_id, info, channel="whatsapp")
        return {"status": "resumed", "response": resp}

    @router.post("/manual-send/{user_id}")
    async def manual_send(user_id: str, request: Request, pool=Depends(get_pool_dep)):  # noqa: B008
        body = await request.json()
        msg = body.get("message", "")
        ch = body.get("channel", "terminal")
        async with pool.acquire() as conn:
            await conn.execute("INSERT INTO chat_messages (user_id, role, content, channel) VALUES ($1, 'assistant', $2, $3)", user_id, msg, ch)
            await conn.execute("UPDATE users SET last_active_at = NOW(), updated_at = NOW() WHERE id = $1", user_id)
            user_row = await conn.fetchrow("SELECT phone_number, email, name FROM users WHERE id = $1", user_id)

        if ch in ("whatsapp", "email") and user_row:
            import httpx
            recipient = user_row["phone_number"] if ch == "whatsapp" else user_row["email"]
            if recipient:
                port = 8001 if ch == "whatsapp" else 8002
                try:
                    async with httpx.AsyncClient(timeout=10) as client:
                        await client.post(
                            f"http://localhost:{port}/send",
                            json={"recipient": recipient, "message": msg},
                        )
                except Exception:  # noqa: BLE001
                    print(f"[dashboard] manual_send forward to {ch} failed for user {user_id}")
        return {"status": "sent"}

    return router
