import streamlit as st
import sqlite3

try:
    import libsql
except ImportError:
    libsql = None
import datetime
import os
import csv
import re
from pathlib import Path
import pandas as pd
from urllib.parse import quote
import streamlit.components.v1 as components
import shutil
import base64
from PIL import Image, ImageDraw, ImageFont
import io
import hashlib
import zipfile
import secrets
import unicodedata
import textwrap
from html import escape


def ajustar_lineas_ticket(texto, ancho=34):
    """Envuelve líneas largas de recibos sin reducir la fuente ni cortar caracteres."""
    resultado = []
    for linea in str(texto).splitlines():
        limpia = linea.strip()
        if not limpia:
            resultado.append("")
        elif set(limpia) <= {"-", "="}:
            resultado.append(limpia)
        else:
            partes = textwrap.wrap(
                limpia, width=ancho, break_long_words=True,
                break_on_hyphens=False, replace_whitespace=False,
                drop_whitespace=True
            ) or [""]
            resultado.extend(partes)
    return "\n".join(resultado)


# --- COMPONENTE DE PATRÓN SEGURO ---
_COMPONENT_DIR = Path(__file__).resolve().parent / "pattern_drawer"
_COMPONENT_DIR.mkdir(parents=True, exist_ok=True)
_COMPONENT_FILE = _COMPONENT_DIR / "index.html"

_HTML_PATRON_CONTENIDO = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <style>
    html, body { margin: 0; padding: 0; background: transparent; }
    canvas { display: block; width: 220px; height: 200px; background: #0f172a; border: 0; cursor: crosshair; touch-action: none; }
  </style>
</head>
<body>
  <canvas id="canvas" width="220" height="200"></canvas>
  <script>
    const READY = 'streamlit:componentReady';
    const RENDER = 'streamlit:render';
    const VALUE = 'streamlit:setComponentValue';
    const HEIGHT = 'streamlit:setFrameHeight';
    const canvas = document.getElementById('canvas');
    const ctx = canvas.getContext('2d');
    const nodes = [
      {id:'1',x:40,y:40},{id:'2',x:110,y:40},{id:'3',x:180,y:40},
      {id:'4',x:40,y:100},{id:'5',x:110,y:100},{id:'6',x:180,y:100},
      {id:'7',x:40,y:160},{id:'8',x:110,y:160},{id:'9',x:180,y:160}
    ];
    const nodeColors = {
      '1':'#ef4444', '2':'#f97316', '3':'#facc15',
      '4':'#22c55e', '5':'#14b8a6', '6':'#06b6d4',
      '7':'#3b82f6', '8':'#8b5cf6', '9':'#ec4899'
    };
    let sequence = [];
    let drawing = false;

    function send(type, data) {
      window.parent.postMessage(Object.assign({isStreamlitMessage:true, type:type}, data || {}), '*');
    }
    function setValue() { send(VALUE, {value:sequence.join(''), dataType:'json'}); }
    function draw() {
      ctx.clearRect(0,0,canvas.width,canvas.height);
      if (sequence.length > 1) {
        const coords = sequence.map(id => nodes.find(n => n.id === id)).filter(Boolean);
        if (coords.length > 1) {
          ctx.beginPath(); ctx.moveTo(coords[0].x,coords[0].y);
          coords.slice(1).forEach(n => ctx.lineTo(n.x,n.y));
          ctx.strokeStyle='#0284c7'; ctx.lineWidth=5; ctx.lineCap='round'; ctx.lineJoin='round'; ctx.stroke();
          ctx.strokeStyle='#38bdf8'; ctx.lineWidth=2.5; ctx.stroke();
        }
      }
      nodes.forEach(n => {
        const active = sequence.includes(n.id);
        const color = nodeColors[n.id] || '#38bdf8';
        if (active) { ctx.beginPath(); ctx.arc(n.x,n.y,18,0,Math.PI*2); ctx.strokeStyle=color; ctx.lineWidth=3; ctx.stroke(); }
        ctx.beginPath(); ctx.arc(n.x,n.y,active?14:9,0,Math.PI*2);
        ctx.fillStyle=active?color:'#17283f'; ctx.fill(); ctx.strokeStyle=color; ctx.lineWidth=2; ctx.stroke();
        ctx.fillStyle=active?'#ffffff':color; ctx.font='bold 10px Arial'; ctx.textAlign='center'; ctx.textBaseline='middle'; ctx.fillText(n.id,n.x,n.y);
      });
    }
    function pointerPosition(e) {
      const r=canvas.getBoundingClientRect();
      return {x:(e.clientX-r.left)*canvas.width/r.width,y:(e.clientY-r.top)*canvas.height/r.height};
    }
    function findPoint(e) {
      const p=pointerPosition(e);
      // Distancia circular real: evita que una diagonal active el punto vecino.
      const hitRadius=15;
      let closest=null, closestDistance=Infinity;
      nodes.forEach(n => {
        const distance=Math.hypot(p.x-n.x,p.y-n.y);
        if(distance<=hitRadius && distance<closestDistance) { closest=n; closestDistance=distance; }
      });
      return closest;
    }
    let activePointerId=null;
    function stopDrawing() {
      if(drawing) { drawing=false; setValue(); }
      try { if(activePointerId!==null) canvas.releasePointerCapture(activePointerId); } catch(_) {}
      activePointerId=null;
    }
    canvas.addEventListener('pointerdown', e => {
      e.preventDefault(); activePointerId=e.pointerId;
      try { canvas.setPointerCapture(activePointerId); } catch(_) {}
      drawing=true; sequence=[];
      const n=findPoint(e); if(n) sequence.push(n.id);
      draw(); setValue();
    });
    canvas.addEventListener('pointermove', e => {
      if(!drawing || (activePointerId!==null && e.pointerId!==activePointerId)) return;
      e.preventDefault(); const n=findPoint(e);
      if(n && !sequence.includes(n.id)) { sequence.push(n.id); draw(); setValue(); }
    });
    canvas.addEventListener('pointerup', stopDrawing);
    canvas.addEventListener('pointercancel', stopDrawing);
    canvas.addEventListener('lostpointercapture', stopDrawing);
    window.addEventListener('blur', stopDrawing);
    let lastResetToken='';
    window.addEventListener('message', e => {
      if(e.data && e.data.type===RENDER) {
        const args=e.data.args||{};
        const incoming=String(args.sequence||'').replace(/[^1-9]/g,'');
        // El token permite limpiar aunque el iframe conserve el valor anterior.
        if(Object.prototype.hasOwnProperty.call(args,'reset_token')) {
          const token=String(args.reset_token ?? '');
          if(token!==lastResetToken) { lastResetToken=token; sequence=[]; drawing=false; draw(); return; }
        }
        if(!drawing) { sequence=incoming.split(''); draw(); }
      }
    });
    send(READY, {apiVersion:1});
    send(HEIGHT, {height:205});
    draw();
  </script>
</body>
</html>"""

_COMPONENT_FILE.write_text(_HTML_PATRON_CONTENIDO, encoding="utf-8")

pattern_drawer_component = components.declare_component(
    "pattern_drawer",
    path=str(_COMPONENT_DIR)
)


# --- COMPONENTE DE FIRMA AUTOMÁTICO ---
_SIGN_DIR = Path(__file__).resolve().parent / "signature_pad"
_SIGN_DIR.mkdir(parents=True, exist_ok=True)
_SIGN_FILE = _SIGN_DIR / "index.html"

_HTML_FIRMA_CONTENIDO = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <style>
    html, body { margin: 0; padding: 0; background: transparent; text-align: center; }
    canvas { display: block; width: 420px; height: 130px; background: #ffffff; border: 2px dashed #38bdf8; border-radius: 8px; cursor: crosshair; touch-action: none; margin: 0 auto; }
  </style>
</head>
<body>
  <canvas id="canvas" width="420" height="130"></canvas>
  <script>
    const READY = 'streamlit:componentReady';
    const RENDER = 'streamlit:render';
    const VALUE = 'streamlit:setComponentValue';
    const HEIGHT = 'streamlit:setFrameHeight';
    const canvas = document.getElementById('canvas');
    const ctx = canvas.getContext('2d');
    let drawing = false;

    function send(type, data) {
      window.parent.postMessage(Object.assign({isStreamlitMessage:true, type:type}, data || {}), '*');
    }
    function setValue(val) { send(VALUE, {value:val, dataType:'json'}); }

    function getPos(e) {
      const r = canvas.getBoundingClientRect();
      return {
        x: (e.clientX - r.left) * (canvas.width / r.width),
        y: (e.clientY - r.top) * (canvas.height / r.height)
      };
    }

    canvas.addEventListener('pointerdown', e => {
      e.preventDefault(); drawing = true;
      const p = getPos(e);
      ctx.beginPath(); ctx.moveTo(p.x, p.y);
    });

    canvas.addEventListener('pointermove', e => {
      if (!drawing) return;
      e.preventDefault();
      const p = getPos(e);
      ctx.lineTo(p.x, p.y);
      ctx.strokeStyle = '#000000'; ctx.lineWidth = 2.5;
      ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.stroke();
      setValue(canvas.toDataURL('image/png'));
    });

    window.addEventListener('pointerup', () => {
      if (drawing) {
        drawing = false;
        setValue(canvas.toDataURL('image/png'));
      }
    });

    window.addEventListener('message', e => {
      if(e.data && e.data.type===RENDER) {
        const incoming = (e.data.args||{}).sequence;
        if(!incoming) {
          ctx.clearRect(0, 0, canvas.width, canvas.height);
        }
      }
    });

    send(READY, {apiVersion:1});
    send(HEIGHT, {height:140});
  </script>
</body>
</html>"""

_SIGN_FILE.write_text(_HTML_FIRMA_CONTENIDO, encoding="utf-8")

signature_pad_component = components.declare_component(
    "signature_pad",
    path=str(_SIGN_DIR)
)


# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(
    page_title="DATACONTROL JD - JADITHCELL COMUNICACIONES",
    page_icon="📱",
    layout="wide",
    initial_sidebar_state="collapsed"
)

VERSION_ACTUAL = "1.8.58"

TAMANO_LETRA_IMPRESION = "14px"
INTERLINEADO_IMPRESION = "1.35"

def obtener_tiempo_colombia():
    return datetime.datetime.utcnow() - datetime.timedelta(hours=5)

# --- CONEXIÓN UNIVERSAL A TURSO / SQLITE ---
def obtener_conexion():
    """Conecta a Turso usando Secrets; si no están disponibles, usa SQLite local."""
    # En ejecución local, st.secrets lanza StreamlitSecretNotFoundError si
    # todavía no existe .streamlit/secrets.toml. Eso no debe impedir usar
    # SQLite local ni arrancar la aplicación.
    try:
        secrets_config = dict(st.secrets)
    except Exception:
        secrets_config = {}

    database_url = str(secrets_config.get("TURSO_DATABASE_URL", "")).strip()
    auth_token = str(secrets_config.get("TURSO_AUTH_TOKEN", "")).strip()
    tiene_secrets = bool(database_url and auth_token)

    if tiene_secrets and libsql is not None:
        return libsql.connect(
            "jadithcell_comunicaciones.db",
            sync_url=database_url,
            auth_token=auth_token,
        )

    return sqlite3.connect("jadithcell_comunicaciones.db", check_same_thread=False)


def consultar_dataframe(conn, query, params=None):
    """Ejecuta una consulta con el cursor nativo y devuelve un DataFrame."""
    cursor = conn.cursor()
    cursor.execute(query, params or ())
    filas = cursor.fetchall()
    columnas = [col[0] for col in cursor.description] if cursor.description else []
    return pd.DataFrame(filas, columns=columnas)


# --- PROGRAMA DE FIDELIZACIÓN ---
PUNTOS_POR_BLOQUE = 2          # 2 puntos por cada $10.000 pagados (2 %)
VALOR_BLOQUE_PUNTOS = 10000.0
VALOR_POR_PUNTO = 100.0        # 100 puntos = $10.000 de descuento


def seguridad_visible(valor):
    """Quita las marcas internas usadas para distinguir PIN de patrón."""
    texto = str(valor or "")
    if texto.startswith("PIN:"):
        return texto[4:]
    if texto.startswith("PATRON:"):
        return texto[7:]
    return texto


def calcular_puntos(valor_pagado):
    """Calcula puntos proporcionalmente sobre el valor efectivamente pagado."""
    try:
        valor = max(float(valor_pagado or 0), 0.0)
        return max(int(round((valor / VALOR_BLOQUE_PUNTOS) * PUNTOS_POR_BLOQUE)), 0)
    except (TypeError, ValueError):
        return 0


def clave_cliente_puntos(cedula, cliente):
    """Usa la cédula como clave; si falta, usa el nombre normalizado."""
    cedula_limpia = re.sub(r"\s+", "", str(cedula or "")).strip()
    if cedula_limpia and cedula_limpia.upper() not in {"N/A", "NA", "SINCC", "SINCEDULA"}:
        return cedula_limpia
    nombre_limpio = " ".join(str(cliente or "").strip().upper().split())
    if not nombre_limpio or nombre_limpio == "CONSUMIDOR FINAL":
        return ""
    return f"NOMBRE:{nombre_limpio}"


def normalizar_nombre_consulta(valor):
    """Normaliza mayúsculas, tildes y espacios para comparar nombres."""
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.upper().split())


def resolver_clave_puntos(conn, cedula, cliente, telefono):
    """Unifica registros previos por nombre/teléfono cuando aparece una cédula."""
    clave_solicitada = clave_cliente_puntos(cedula, cliente)
    if not clave_solicitada:
        return ""
    cursor = conn.cursor()
    cursor.execute("SELECT cedula, cliente, telefono, puntos_disponibles FROM clientes_puntos")
    filas = cursor.fetchall()
    clave_ya_existe = any(str(f[0]) == clave_solicitada for f in filas)

    nombre = normalizar_nombre_consulta(cliente)
    if clave_solicitada.startswith("NOMBRE:"):
        telefono4_solicitado = re.sub(r"\D", "", str(telefono or ""))[-4:]
        for clave_existente, nombre_existente, telefono_existente, _ in filas:
            if not str(clave_existente).startswith("NOMBRE:") and normalizar_nombre_consulta(nombre_existente) == nombre:
                t4_existente = re.sub(r"\D", "", str(telefono_existente or ""))[-4:]
                if not telefono4_solicitado or not t4_existente or telefono4_solicitado == t4_existente:
                    return str(clave_existente)

    telefono4 = re.sub(r"\D", "", str(telefono or ""))[-4:]
    for clave_existente, nombre_existente, telefono_existente, _ in filas:
        if str(clave_existente) == clave_solicitada:
            return clave_solicitada
        coincide_nombre = nombre and normalizar_nombre_consulta(nombre_existente) == nombre
        telefono_existente4 = re.sub(r"\D", "", str(telefono_existente or ""))[-4:]
        coincide_telefono = bool(telefono4) and telefono4 == telefono_existente4
        es_nombre = str(clave_existente).startswith("NOMBRE:")
        if es_nombre and coincide_nombre and (not telefono4 or not telefono_existente4 or coincide_telefono):
            cursor.execute("SELECT puntos_disponibles FROM clientes_puntos WHERE cedula = ?", (clave_existente,))
            saldo_antiguo = int((cursor.fetchone() or [0])[0] or 0)
            cursor.execute("UPDATE movimientos_puntos SET cedula = ? WHERE cedula = ?", (clave_solicitada, clave_existente))
            cursor.execute(
                "INSERT INTO clientes_puntos (cedula, cliente, telefono, puntos_disponibles, actualizado) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(cedula) DO UPDATE SET "
                "puntos_disponibles=clientes_puntos.puntos_disponibles + excluded.puntos_disponibles, "
                "cliente=excluded.cliente, telefono=excluded.telefono, actualizado=excluded.actualizado",
                (clave_solicitada, str(cliente or "").strip(), str(telefono or "").strip(), saldo_antiguo, obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")),
            )
            cursor.execute("DELETE FROM clientes_puntos WHERE cedula = ?", (clave_existente,))
            return clave_solicitada
    return clave_solicitada


def registrar_puntos(conn, cedula, cliente, telefono, valor_pagado, tipo_movimiento, referencia, detalle):
    """Registra puntos y reutiliza el registro unificado del cliente."""
    cedula_limpia = resolver_clave_puntos(conn, cedula, cliente, telefono)
    if not cedula_limpia:
        return 0
    puntos = calcular_puntos(valor_pagado)
    if puntos <= 0:
        return 0
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM movimientos_puntos WHERE cedula = ? AND tipo_movimiento = ? AND referencia = ?",
        (cedula_limpia, tipo_movimiento, str(referencia)),
    )
    if cursor.fetchone():
        return 0
    fecha_puntos = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        "INSERT INTO clientes_puntos (cedula, cliente, telefono, puntos_disponibles, actualizado) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(cedula) DO UPDATE SET cliente=excluded.cliente, telefono=excluded.telefono, "
        "puntos_disponibles=clientes_puntos.puntos_disponibles + excluded.puntos_disponibles, actualizado=excluded.actualizado",
        (cedula_limpia, str(cliente or "").strip(), str(telefono or "").strip(), puntos, fecha_puntos),
    )
    cursor.execute(
        "INSERT INTO movimientos_puntos (cedula, cliente, puntos, tipo_movimiento, referencia, valor_pagado, detalle, fecha) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (cedula_limpia, str(cliente or "").strip(), puntos, tipo_movimiento, str(referencia), float(valor_pagado or 0), detalle, fecha_puntos),
    )
    return puntos


def redimir_puntos_cliente(conn, claves, puntos_a_redimir, cliente, telefono):
    """Descuenta puntos de todas las claves unificadas y deja trazabilidad."""
    puntos_solicitados = int(puntos_a_redimir or 0)
    if puntos_solicitados <= 0:
        return False, "Indica una cantidad de puntos mayor que cero."
    cursor = conn.cursor()
    marcadores = ",".join("?" for _ in claves)
    cursor.execute(
        f"SELECT cedula, puntos_disponibles FROM clientes_puntos WHERE cedula IN ({marcadores}) ORDER BY cedula",
        tuple(claves),
    )
    saldos = cursor.fetchall()
    saldo_total = sum(int(fila[1] or 0) for fila in saldos)
    if puntos_solicitados > saldo_total:
        return False, f"El cliente solo tiene {saldo_total} puntos disponibles."

    restante = puntos_solicitados
    referencia_base = obtener_tiempo_colombia().strftime("%Y%m%d%H%M%S%f")
    for clave, saldo in saldos:
        descontar = min(restante, int(saldo or 0))
        if descontar <= 0:
            continue
        cursor.execute(
            "UPDATE clientes_puntos SET puntos_disponibles = puntos_disponibles - ?, actualizado = ? WHERE cedula = ?",
            (descontar, obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S"), clave),
        )
        cursor.execute(
            "INSERT INTO movimientos_puntos (cedula, cliente, puntos, tipo_movimiento, referencia, valor_pagado, detalle, fecha) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                clave,
                str(cliente or "").strip(),
                -descontar,
                "REDENCION",
                f"REDENCION-{referencia_base}-{clave}",
                0.0,
                f"Redención de {descontar} punto(s) por ${descontar * VALOR_POR_PUNTO:,.0f}",
                obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        restante -= descontar
        if restante <= 0:
            break
    conn.commit()
    return True, f"Se redimieron {puntos_solicitados} puntos (${puntos_solicitados * VALOR_POR_PUNTO:,.0f})."


def ajustar_puntos_cliente(conn, cedula, cliente, telefono, ajuste, motivo):
    """Aplica una corrección administrativa de puntos y la deja en el historial."""
    ajuste = int(ajuste or 0)
    clave = clave_cliente_puntos(cedula, cliente)
    nombre = str(cliente or "").strip()
    if not clave or not nombre:
        return False, "Indica el nombre y la cédula o el nombre del cliente."
    if ajuste == 0:
        return False, "El ajuste no puede ser cero."
    if not str(motivo or "").strip():
        return False, "Escribe el motivo de la corrección."

    cursor = conn.cursor()
    cursor.execute("SELECT puntos_disponibles FROM clientes_puntos WHERE cedula = ?", (clave,))
    fila = cursor.fetchone()
    saldo_actual = int(fila[0] or 0) if fila else 0
    saldo_nuevo = saldo_actual + ajuste
    if saldo_nuevo < 0:
        return False, f"El ajuste dejaría el saldo en negativo. Saldo actual: {saldo_actual} puntos."

    ahora = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        "INSERT INTO clientes_puntos (cedula, cliente, telefono, puntos_disponibles, actualizado) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(cedula) DO UPDATE SET cliente=excluded.cliente, telefono=excluded.telefono, "
        "puntos_disponibles=excluded.puntos_disponibles, actualizado=excluded.actualizado",
        (clave, nombre, str(telefono or "").strip(), saldo_nuevo, ahora),
    )
    cursor.execute(
        "INSERT INTO movimientos_puntos (cedula, cliente, puntos, tipo_movimiento, referencia, valor_pagado, detalle, fecha) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            clave,
            nombre,
            ajuste,
            "CORRECCION ADMINISTRATIVA",
            f"CORRECCION-{ahora.replace('-', '').replace(':', '').replace(' ', '')}-{clave}",
            0.0,
            str(motivo).strip(),
            ahora,
        ),
    )
    conn.commit()
    accion = "agregaron" if ajuste > 0 else "retiraron"
    return True, f"Se {accion} {abs(ajuste)} punto(s). Nuevo saldo: {saldo_nuevo} puntos."


def unificar_clientes_puntos(conn, claves, nueva_cedula, nuevo_nombre, nuevo_telefono):
    """Consolida registros de puntos, corrige datos y mueve todo el historial."""
    nombre_final = str(nuevo_nombre or "").strip()
    clave_final = clave_cliente_puntos(nueva_cedula, nombre_final)
    if not clave_final or not nombre_final:
        return False, "El nombre y la cédula (o el nombre si no tiene cédula) son obligatorios."
    claves_unicas = list(dict.fromkeys(str(clave) for clave in claves if str(clave).strip()))
    if len(claves_unicas) < 2:
        return False, "Selecciona dos registros diferentes para unificarlos."

    cursor = conn.cursor()
    try:
        marcadores = ",".join("?" for _ in claves_unicas)
        cursor.execute(
            f"SELECT cedula, puntos_disponibles FROM clientes_puntos WHERE cedula IN ({marcadores})",
            tuple(claves_unicas),
        )
        filas = cursor.fetchall()
        puntos_totales = sum(int(fila[1] or 0) for fila in filas)
        ahora = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute(
            "SELECT id, tipo_movimiento, referencia FROM movimientos_puntos WHERE cedula IN (" + marcadores + ")",
            tuple(claves_unicas),
        )
        movimientos = cursor.fetchall()
        for movimiento_id, tipo_movimiento, referencia in movimientos:
            cursor.execute(
                "SELECT id FROM movimientos_puntos WHERE cedula = ? AND tipo_movimiento = ? AND referencia = ? AND id <> ?",
                (clave_final, tipo_movimiento, referencia, movimiento_id),
            )
            if cursor.fetchone():
                cursor.execute("DELETE FROM movimientos_puntos WHERE id = ?", (movimiento_id,))
            else:
                cursor.execute(
                    "UPDATE movimientos_puntos SET cedula = ?, cliente = ? WHERE id = ?",
                    (clave_final, nombre_final, movimiento_id),
                )

        cursor.execute(
            "DELETE FROM clientes_puntos WHERE cedula IN (" + marcadores + ")",
            tuple(claves_unicas),
        )
        cursor.execute(
            "INSERT INTO clientes_puntos (cedula, cliente, telefono, puntos_disponibles, actualizado) VALUES (?, ?, ?, ?, ?) ",
            (clave_final, nombre_final, str(nuevo_telefono or "").strip(), puntos_totales, ahora),
        )
        conn.commit()
        return True, f"Cliente unificado correctamente con {puntos_totales} puntos."
    except Exception as ex:
        try:
            conn.rollback()
        except Exception:
            pass
        return False, f"No se pudo unificar el cliente y no se aplicaron cambios: {ex}"


def reconstruir_saldos_puntos(conn):
    """Restaura filas resumen faltantes a partir del historial de movimientos."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT cedula, COALESCE(SUM(puntos), 0), MAX(cliente), MAX(fecha) "
        "FROM movimientos_puntos GROUP BY cedula"
    )
    for clave, saldo, nombre, fecha in cursor.fetchall():
        cursor.execute("SELECT 1 FROM clientes_puntos WHERE cedula = ?", (clave,))
        if not cursor.fetchone():
            try:
                cursor.execute(
                    "SELECT telefono FROM ventas WHERE cedula = ? ORDER BY id DESC LIMIT 1",
                    (clave,),
                )
                telefono = (cursor.fetchone() or [""])[0]
            except Exception:
                telefono = ""
            cursor.execute(
                "INSERT INTO clientes_puntos (cedula, cliente, telefono, puntos_disponibles, actualizado) VALUES (?, ?, ?, ?, ?)",
                (clave, nombre or "Cliente sin nombre", telefono or "", int(saldo or 0), fecha or obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")),
            )
    conn.commit()


def obtener_puntos_cliente(cedula, cliente=""):
    """Devuelve solo los puntos; usa nombre cuando falta la cédula."""
    cedula_limpia = clave_cliente_puntos(cedula, cliente)
    if not cedula_limpia:
        return 0
    try:
        conn = obtener_conexion()
        cursor = conn.cursor()
        cursor.execute("SELECT puntos_disponibles FROM clientes_puntos WHERE cedula = ?", (cedula_limpia,))
        fila = cursor.fetchone()
        conn.close()
        return int(fila[0] or 0) if fila else 0
    except Exception:
        return 0


@st.fragment(run_every="10s")
def mostrar_seguimiento_publico(token):
    """Vista pública: solo permite consultar una orden con token + orden + últimos 4 de cédula."""
    logo_publico_b64 = ""
    empresa_publica = "DATACONTROL JD"
    try:
        conn_logo_publico = obtener_conexion()
        cur_logo_publico = conn_logo_publico.cursor()
        cur_logo_publico.execute("SELECT nombre_empresa, logo_path FROM configuracion WHERE id = 1")
        fila_logo_publico = cur_logo_publico.fetchone()
        conn_logo_publico.close()
        if fila_logo_publico:
            empresa_publica = str(fila_logo_publico[0] or empresa_publica)
            ruta_logo_publico = str(fila_logo_publico[1] or "")
            if ruta_logo_publico and os.path.exists(ruta_logo_publico):
                with open(ruta_logo_publico, "rb") as archivo_logo_publico:
                    logo_publico_b64 = base64.b64encode(archivo_logo_publico.read()).decode("ascii")
    except Exception:
        pass
    logo_publico_html = (
        f'<img src="data:image/png;base64,{logo_publico_b64}" alt="Logo del negocio" '
        'style="width:86px;height:86px;object-fit:contain;background:#fff;border-radius:50%;padding:5px;display:block;" />'
        if logo_publico_b64 else
        '<div style="width:86px;height:86px;border-radius:50%;background:#fff;color:#08783c;display:grid;place-items:center;font-weight:900;font-size:25px;">JD</div>'
    )
    st.markdown("""
    <style>
      .tracking-shell { max-width: 720px; margin: 0 auto; }
      .tracking-hero { background: linear-gradient(135deg,#08783c,#18a957); color:white; padding:28px; border-radius:0 0 24px 24px; }
      .tracking-brand { display:flex; align-items:center; gap:14px; }
      .tracking-card { background:#ffffff; border:1px solid #dce9e0; border-radius:18px; padding:22px; margin:18px auto; box-shadow:0 7px 22px rgba(31,72,51,.08); color:#17212b; }
      .tracking-pill { display:inline-block; background:#fff4d9; color:#9b6200; border-radius:99px; padding:7px 12px; font-weight:800; font-size:13px; }
      .tracking-note { background:#f0faf4; border-left:4px solid #18a957; border-radius:10px; padding:13px; color:#285d40; }
      .tracking-footer { text-align:center; color:#687582; font-size:12px; padding:10px 20px 30px; }
    </style>
    """, unsafe_allow_html=True)
    st.markdown('<div class="tracking-shell">', unsafe_allow_html=True)
    st.markdown(f'<div class="tracking-hero"><div class="tracking-brand">{logo_publico_html}<div><div style="font-size:18px;font-weight:800;">Seguimiento de servicio técnico</div></div></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="tracking-card"><h2 style="margin-top:0">Consulta tu reparación</h2><p>Ingresa el número de orden y el dato de validación indicado en el mensaje de WhatsApp. Si registraste cédula, usa sus últimos 4 dígitos. Si no registraste cédula, usa tu nombre completo o los últimos 4 dígitos del teléfono.</p>', unsafe_allow_html=True)
    with st.form("form_consulta_seguimiento"):
        numero_consulta = st.text_input("Número de orden", placeholder="Ejemplo: 0120 o 120")
        metodo_consulta = st.radio(
            "Validar consulta con",
            ["Cédula", "Nombre completo", "Teléfono"],
            horizontal=True,
            key="metodo_validacion_seguimiento",
        )
        if metodo_consulta == "Cédula":
            dato_consulta = st.text_input("Últimos 4 dígitos de la cédula", max_chars=4, placeholder="Ejemplo: 2858")
        elif metodo_consulta == "Nombre completo":
            dato_consulta = st.text_input(
                "Nombre completo del cliente",
                placeholder="Ejemplo: José Martínez",
                help="Escribe el nombre completo tal como fue registrado. No se aceptan solo nombres o apellidos parciales.",
            )
        else:
            dato_consulta = st.text_input(
                "Últimos 4 dígitos del teléfono",
                max_chars=4,
                placeholder="Ejemplo: 5590",
                help="Escribe exactamente los últimos 4 números del teléfono registrado.",
            )
        consultar = st.form_submit_button("🔎 Consultar estado", type="primary", use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)

    resultado = st.session_state.get("seguimiento_resultado")
    consulta_id_guardada = st.session_state.get("seguimiento_consultado_id")
    if resultado and consulta_id_guardada:
        # Refresca la orden desde Turso en cada ejecución del fragmento para que
        # el cliente vea los cambios de estado sin volver a enviar el formulario.
        conn_refresco = obtener_conexion()
        cur_refresco = conn_refresco.cursor()
        try:
            cur_refresco.execute(
                """SELECT id, cliente, cedula, telefono, equipo, estado, fecha, falla, detalles_chequeo
                   FROM ordenes_servicio
                   WHERE id = ? AND seguimiento_token = ?""",
                (int(consulta_id_guardada), token),
            )
            fila_refrescada = cur_refresco.fetchone()
            if fila_refrescada:
                resultado = fila_refrescada
                st.session_state.seguimiento_resultado = fila_refrescada
            else:
                resultado = None
                st.session_state.pop("seguimiento_resultado", None)
                st.session_state.pop("seguimiento_consultado_id", None)
        finally:
            conn_refresco.close()
    if consultar:
        numero_limpio = re.sub(r"\D", "", str(numero_consulta or ""))
        dato_limpio = str(dato_consulta or "").strip()
        dato_digitos = re.sub(r"\D", "", dato_limpio)[-4:]
        if not numero_limpio or not dato_limpio:
            st.error("Escribe el número de orden y el dato de validación solicitado.")
            resultado = None
        else:
            conn_publico = obtener_conexion()
            cur_publico = conn_publico.cursor()
            try:
                cur_publico.execute(
                    """SELECT id, cliente, cedula, telefono, equipo, estado, fecha, falla, detalles_chequeo
                       FROM ordenes_servicio
                       WHERE id = ? AND seguimiento_token = ?""",
                    (int(numero_limpio), token),
                )
                fila_publica = cur_publico.fetchone()
                if fila_publica:
                    cedula_guardada = re.sub(r"\D", "", str(fila_publica[2] or ""))
                    telefono_guardado = re.sub(r"\D", "", str(fila_publica[3] or ""))
                    nombre_guardado = normalizar_nombre_consulta(fila_publica[1])
                    if metodo_consulta == "Cédula":
                        validacion_ok = bool(cedula_guardada) and len(dato_digitos) == 4 and cedula_guardada[-4:] == dato_digitos
                    elif metodo_consulta == "Nombre completo":
                        # El nombre completo solo es una alternativa cuando no se registró cédula.
                        # Se normalizan tildes, mayúsculas y espacios, pero se exige coincidencia completa.
                        nombre_consultado = normalizar_nombre_consulta(dato_limpio)
                        validacion_ok = (
                            not cedula_guardada
                            and bool(nombre_consultado)
                            and nombre_consultado == nombre_guardado
                        )
                    else:
                        # El teléfono solo es una alternativa cuando no se registró cédula.
                        validacion_ok = (
                            not cedula_guardada
                            and len(dato_digitos) == 4
                            and bool(telefono_guardado)
                            and telefono_guardado[-4:] == dato_digitos
                        )
                    if validacion_ok:
                        resultado = fila_publica
                        st.session_state.seguimiento_resultado = fila_publica
                        st.session_state.seguimiento_consultado_id = int(fila_publica[0])
                    else:
                        resultado = None
                else:
                    resultado = None
            except Exception:
                resultado = None
            finally:
                conn_publico.close()
            if resultado is None:
                st.session_state.pop("seguimiento_resultado", None)
                st.session_state.pop("seguimiento_consultado_id", None)
                st.error("No pudimos validar esos datos. Revisa el número de orden y el dato de validación ingresado.")

    if resultado:
        oid, cliente, cedula, telefono, equipo, estado, fecha, falla, notas = resultado
        estado_texto = str(estado or "PENDIENTE").upper()
        if estado_texto in ("ENTREGADO", "SIN SOLUCIÓN - ENTREGADO"):
            st.warning("Esta orden ya fue entregada. El enlace de seguimiento ya no está disponible.")
            st.session_state.pop("seguimiento_resultado", None)
            st.session_state.pop("seguimiento_consultado_id", None)
            st.markdown('</div>', unsafe_allow_html=True)
            st.stop()

        estados = ["PENDIENTE", "EN REVISIÓN", "ESPERANDO REPUESTO", "EN PROCESO", "REPARADO", "ENTREGADO"]
        if estado_texto == "SIN SOLUCIÓN":
            estados = ["PENDIENTE", "EN REVISIÓN", "SIN SOLUCIÓN"]
        elif estado_texto == "SIN SOLUCIÓN - ENTREGADO":
            estados = ["PENDIENTE", "EN REVISIÓN", "SIN SOLUCIÓN", "SIN SOLUCIÓN - ENTREGADO"]
        indice = estados.index(estado_texto) if estado_texto in estados else 0
        estado_publico_html = etiqueta_estado_html(estado_texto)
        st.markdown(f'<div class="tracking-card"><div style="color:#08783c;font-size:12px;font-weight:800;letter-spacing:1px">ORDEN DE SERVICIO</div><h2 style="margin:8px 0">#{int(oid):04d}</h2>{estado_publico_html}<hr><p><b>Cliente:</b> {escape(str(cliente or ""))}</p><p><b>Equipo:</b> {escape(str(equipo or ""))}</p><p><b>Fecha de ingreso:</b> {escape(str(fecha or ""))}</p></div>', unsafe_allow_html=True)
        st.markdown('<div class="tracking-card"><h3 style="margin-top:0">Estado de tu equipo</h3>', unsafe_allow_html=True)
        for pos, nombre_estado in enumerate(estados):
            icono = "🟢" if pos < indice else ("🟠" if pos == indice else "⚪")
            st.markdown(f"**{icono} {nombre_estado.title()}**")
            if pos == indice:
                st.caption("Este es el estado actual de tu equipo.")
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('<div class="tracking-card"><h3 style="margin-top:0">📷 Evidencias del equipo</h3>', unsafe_allow_html=True)
        conn_ev_publico = obtener_conexion()
        cur_ev_publico = conn_ev_publico.cursor()
        cur_ev_publico.execute("SELECT nombre_archivo, contenido, tipo_mime FROM evidencias_orden WHERE orden_id = ? ORDER BY id ASC", (int(oid),))
        evidencias_publicas = cur_ev_publico.fetchall()
        conn_ev_publico.close()
        if evidencias_publicas:
            for nombre_archivo, contenido, tipo_mime in evidencias_publicas:
                st.caption(str(nombre_archivo))
                st.image(contenido, use_container_width=True)
        else:
            st.caption("Todavía no hay evidencias fotográficas disponibles para esta orden.")
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('<div class="tracking-card"><div class="tracking-note">La información se actualiza automáticamente cada vez que consultes este enlace. Cuando la orden pase a ENTREGADO, el seguimiento quedará bloqueado.</div></div>', unsafe_allow_html=True)
    st.markdown('<div class="tracking-footer">Consulta protegida con número de orden y últimos 4 dígitos de la cédula.<br>No se muestran precios, abonos, IMEI, firma ni notas internas.</div></div>', unsafe_allow_html=True)


# --- TEMA VISUAL DATACONTROL JD: ADAPTACIÓN DE LA VERSIÓN DE ESCRITORIO ---
# Este bloque contiene únicamente estilos CSS. No modifica la lógica, consultas,
# formularios, sesiones, base de datos ni acciones de la aplicación.
st.markdown("""
<style>
:root {
    --dc-bg: #081321;
    --dc-panel: #101d30;
    --dc-panel-2: #17283f;
    --dc-panel-3: #0c192a;
    --dc-line: #2a3c54;
    --dc-text: #edf4fb;
    --dc-muted: #9aadc2;
    --dc-cyan: #4bd0dc;
    --dc-cyan-strong: #27b9c8;
    --dc-green: #1cab7a;
    --dc-green-dark: #12865f;
    --dc-blue: #347ff0;
    --dc-yellow: #efbb5c;
    --dc-red: #ed6573;
    --dc-shadow: 0 16px 38px rgba(1, 8, 20, .28);
}

/* Fondo, tipografía y ancho general */
.stApp {
    background:
        radial-gradient(900px 460px at 10% -12%, rgba(75,208,220,.13), transparent 68%),
        var(--dc-bg) !important;
    color: var(--dc-text) !important;
    font-family: "Segoe UI", Arial, sans-serif !important;
    line-height: 1.45;
}
.main .block-container {
    max-width: 1480px;
    padding-top: 1.25rem;
    padding-bottom: 3.5rem;
}

/* Barra lateral y control de sesión */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0d1727 0%, #081321 100%) !important;
    border-right: 1px solid rgba(75,208,220,.16);
}
section[data-testid="stSidebar"] > div {
    background: transparent !important;
}

/* Tarjetas y paneles */
.jd-card,
div[data-testid="stExpander"],
div[data-testid="stForm"] {
    background: linear-gradient(145deg, rgba(17,31,50,.98), rgba(15,27,45,.98)) !important;
    border: 1px solid var(--dc-line) !important;
    border-radius: 14px !important;
    box-shadow: var(--dc-shadow);
}
.jd-card {
    padding: 16px !important;
    margin: 10px 0 !important;
}
.jd-card-inner {
    background: var(--dc-panel-2) !important;
    border: 1px solid rgba(42,60,84,.75) !important;
    border-radius: 10px !important;
    padding: 12px !important;
}

/* Pantalla de acceso seguro: misma identidad visual de las demás secciones. */
div[data-testid="stForm"]:has(input[type="password"]) {
    background:
        radial-gradient(circle at 88% 8%, rgba(75,208,220,.12), transparent 30%),
        linear-gradient(145deg, #122640 0%, #0c192a 100%) !important;
    border: 1px solid rgba(75,208,220,.55) !important;
    border-radius: 20px !important;
    padding: 24px 24px 20px !important;
    box-shadow: 0 0 0 1px rgba(52,127,240,.18), 0 18px 42px rgba(1,8,20,.42) !important;
}
div[data-testid="stForm"]:has(input[type="password"]) label {
    color: #bfefff !important;
    font-weight: 800 !important;
    letter-spacing: .02em !important;
}
div[data-testid="stForm"]:has(input[type="password"]) input {
    background: #081321 !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border: 1px solid #31516e !important;
    border-radius: 12px !important;
    padding: 11px 13px !important;
}
div[data-testid="stForm"]:has(input[type="password"]) input:focus {
    border-color: #4bd0dc !important;
    box-shadow: 0 0 0 2px rgba(75,208,220,.18) !important;
}
div[data-testid="stForm"]:has(input[type="password"]) button[kind="primaryFormSubmit"] {
    background: linear-gradient(135deg, #1cab7a, #12865f) !important;
    border: 1px solid #6ee7b7 !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-weight: 900 !important;
    letter-spacing: .02em !important;
    min-height: 46px !important;
    box-shadow: 0 7px 18px rgba(28,171,122,.24) !important;
}
div[data-testid="stForm"]:has(input[type="password"]) button[kind="primaryFormSubmit"]:hover {
    filter: brightness(1.12);
    transform: translateY(-1px);
}
.login-brand {
    text-align: center;
    margin: 0 auto 16px;
}
.login-brand-mark {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 86px;
    height: 86px;
    border-radius: 20px;
    background: linear-gradient(145deg, #164e63, #12304b);
    border: 2px solid #4bd0dc;
    box-shadow: 0 0 0 5px rgba(75,208,220,.10), 0 10px 24px rgba(1,8,20,.30);
    overflow: hidden;
    padding: 8px;
    box-sizing: border-box;
    font-size: 30px;
}
.login-brand-mark img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
}
.login-brand-title {
    color: #edf4fb;
    margin: 12px 0 3px;
    font-size: 25px;
    font-weight: 900;
    letter-spacing: .02em;
}
.login-brand-subtitle {
    color: #9aadc2;
    margin: 0;
    font-size: 13px;
}
.login-footnote {
    display: inline-block;
    color: #bff7ff;
    text-align: center;
    font-size: 10px;
    font-weight: 900;
    letter-spacing: .04em;
    background: linear-gradient(135deg, rgba(22,78,99,.9), rgba(12,46,59,.9));
    border: 1px solid #06b6d4;
    border-radius: 999px;
    padding: 7px 14px;
    margin: 14px auto 0;
    box-shadow: 0 0 0 2px rgba(6,182,212,.10), 0 5px 14px rgba(0,0,0,.18);
}
/* Botón Guardar Orden: compacto, centrado y diferenciado del resto del formulario. */
div[class*="st-key-t_btn_save_"] {
    display: flex !important;
    justify-content: center !important;
    width: 100% !important;
}
div[class*="st-key-t_btn_save_"] button {
    width: auto !important;
    min-width: 205px !important;
    max-width: 235px !important;
    margin: 0 auto !important;
    padding: 11px 20px !important;
    border-radius: 999px !important;
    background: linear-gradient(135deg, #f59e0b, #c2410c) !important;
    border: 2px solid #fde68a !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    font-weight: 900 !important;
    letter-spacing: .02em !important;
    box-shadow: 0 0 0 2px rgba(253,230,138,.14), 0 7px 18px rgba(245,158,11,.32) !important;
}
div[class*="st-key-t_btn_save_"] button:hover {
    filter: brightness(1.12) !important;
    box-shadow: 0 0 0 3px rgba(253,230,138,.16), 0 9px 22px rgba(245,158,11,.42) !important;
    transform: translateY(-1px);
}
div[class*="st-key-t_btn_save_"] button * {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    font-weight: 900 !important;
}

/* Encabezados y etiquetas visuales */
h1, h2, h3, h4, h5, h6,
[data-testid="stMarkdownContainer"] strong {
    color: var(--dc-text);
}
.lbl-amarillo {
    color: var(--dc-yellow) !important;
    font-weight: 700 !important;
    font-size: 13px !important;
    letter-spacing: .01em;
}

/* Cápsulas de datos del cliente en Crear Orden de Servicio. Se usan selectores
   por parte de la clase dinámica para que funcionen con cualquier contador de
   formulario y en equipos de escritorio, tabletas y teléfonos. */
[class*="st-key-t_ced_"] > div,
[class*="st-key-t_cli_"] > div,
[class*="st-key-t_tel_"] > div,
[class*="st-key-t_dir_"] > div {
    background: linear-gradient(145deg, #102b43, #0c1f34) !important;
    border: 1px solid #2b7897 !important;
    border-left: 4px solid #38bdf8 !important;
    border-radius: 14px !important;
    padding: 10px 12px 12px !important;
    margin: 0 0 12px 0 !important;
    box-shadow: 0 5px 14px rgba(8, 19, 33, .28) !important;
}
[class*="st-key-t_ced_"] label,
[class*="st-key-t_cli_"] label,
[class*="st-key-t_tel_"] label,
[class*="st-key-t_dir_"] label {
    color: #7dd3fc !important;
    font-weight: 850 !important;
    letter-spacing: .01em !important;
}
[class*="st-key-t_ced_"] input,
[class*="st-key-t_cli_"] input,
[class*="st-key-t_tel_"] input,
[class*="st-key-t_dir_"] input {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
[class*="st-key-t_ced_"] div[data-baseweb="input"],
[class*="st-key-t_cli_"] div[data-baseweb="input"],
[class*="st-key-t_tel_"] div[data-baseweb="input"],
[class*="st-key-t_dir_"] div[data-baseweb="input"] {
    background: #0c192a !important;
    border: 1px solid #3b7190 !important;
    border-radius: 10px !important;
}
[class*="st-key-t_ced_"] div[data-baseweb="input"]:focus-within,
[class*="st-key-t_cli_"] div[data-baseweb="input"]:focus-within,
[class*="st-key-t_tel_"] div[data-baseweb="input"]:focus-within,
[class*="st-key-t_dir_"] div[data-baseweb="input"]:focus-within {
    border-color: #38bdf8 !important;
    box-shadow: 0 0 0 2px rgba(56, 189, 248, .22) !important;
}

/* Cápsulas independientes para los datos del servicio, equipo, costos e
   inventario. Cada color identifica visualmente una función diferente. */
[class*="st-key-t_fa_"] > div,
[class*="st-key-modelo_eq_"] > div,
[class*="st-key-t_im_"] > div,
[class*="st-key-t_cos_"] > div,
[class*="st-key-t_abo_"] > div,
[class*="st-key-material_select_"] > div,
[class*="st-key-material_cantidad_"] > div {
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    border: 1px solid #334155 !important;
    border-radius: 14px !important;
    padding: 10px 12px 12px !important;
    margin: 0 0 12px 0 !important;
    box-shadow: 0 5px 14px rgba(8, 19, 33, .28) !important;
}
[class*="st-key-t_fa_"] > div { border-left: 4px solid #ef4444 !important; }
[class*="st-key-modelo_eq_"] > div { border-left: 4px solid #a78bfa !important; }
[class*="st-key-t_im_"] > div { border-left: 4px solid #f59e0b !important; }
[class*="st-key-t_cos_"] > div { border-left: 4px solid #22c55e !important; }
[class*="st-key-t_abo_"] > div { border-left: 4px solid #facc15 !important; }
[class*="st-key-material_select_"] > div { border-left: 4px solid #38bdf8 !important; }
[class*="st-key-material_cantidad_"] > div { border-left: 4px solid #14b8a6 !important; }

[class*="st-key-t_fa_"] label { color: #fca5a5 !important; font-weight: 850 !important; }
[class*="st-key-modelo_eq_"] label { color: #c4b5fd !important; font-weight: 850 !important; }
[class*="st-key-t_im_"] label { color: #fcd34d !important; font-weight: 850 !important; }
[class*="st-key-t_cos_"] label { color: #86efac !important; font-weight: 850 !important; }
[class*="st-key-t_abo_"] label { color: #fde68a !important; font-weight: 850 !important; }
[class*="st-key-material_select_"] label { color: #7dd3fc !important; font-weight: 850 !important; }
[class*="st-key-material_cantidad_"] label { color: #5eead4 !important; font-weight: 850 !important; }

[class*="st-key-t_fa_"] textarea,
[class*="st-key-t_im_"] input,
[class*="st-key-t_cos_"] input,
[class*="st-key-t_abo_"] input,
[class*="st-key-material_cantidad_"] input {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
[class*="st-key-t_fa_"] textarea,
[class*="st-key-modelo_eq_"] div[data-baseweb="select"],
[class*="st-key-t_im_"] div[data-baseweb="input"],
[class*="st-key-t_cos_"] div[data-baseweb="input"],
[class*="st-key-t_abo_"] div[data-baseweb="input"],
[class*="st-key-material_select_"] div[data-baseweb="select"],
[class*="st-key-material_cantidad_"] div[data-baseweb="input"] {
    background: #0c192a !important;
    border: 1px solid #475569 !important;
    border-radius: 10px !important;
}

/* Cápsulas del Banco de Reparación. Los colores distinguen materiales,
   diagnóstico, costos, comunicación, notas y control de estado. */
[class*="st-key-producto_adicional_ficha_"] > div,
[class*="st-key-cantidad_adicional_ficha_"] > div,
[class*="st-key-edit_falla_"] > div,
[class*="st-key-edit_novedad_"] > div,
[class*="st-key-edit_costo_"] > div,
[class*="st-key-edit_telefono_"] > div,
[class*="st-key-edit_notas_"] > div,
[class*="st-key-sum_abo_"] > div,
[class*="st-key-edit_est_"] > div {
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    border: 1px solid #334155 !important;
    border-radius: 14px !important;
    padding: 10px 12px 12px !important;
    margin: 0 0 12px 0 !important;
    box-shadow: 0 5px 14px rgba(8, 19, 33, .28) !important;
}
[class*="st-key-producto_adicional_ficha_"] > div { border-left: 4px solid #38bdf8 !important; }
[class*="st-key-cantidad_adicional_ficha_"] > div { border-left: 4px solid #14b8a6 !important; }
[class*="st-key-edit_falla_"] > div { border-left: 4px solid #ef4444 !important; }
[class*="st-key-edit_novedad_"] > div { border-left: 4px solid #f97316 !important; }
[class*="st-key-edit_costo_"] > div { border-left: 4px solid #22c55e !important; }
[class*="st-key-edit_telefono_"] > div { border-left: 4px solid #06b6d4 !important; }
[class*="st-key-edit_notas_"] > div { border-left: 4px solid #8b5cf6 !important; }
[class*="st-key-sum_abo_"] > div { border-left: 4px solid #facc15 !important; }
[class*="st-key-edit_est_"] > div { border-left: 4px solid #a78bfa !important; }

[class*="st-key-producto_adicional_ficha_"] label { color: #7dd3fc !important; font-weight: 850 !important; }
[class*="st-key-cantidad_adicional_ficha_"] label { color: #5eead4 !important; font-weight: 850 !important; }
[class*="st-key-edit_falla_"] label { color: #fca5a5 !important; font-weight: 850 !important; }
[class*="st-key-edit_novedad_"] label { color: #fdba74 !important; font-weight: 850 !important; }
[class*="st-key-edit_costo_"] label { color: #86efac !important; font-weight: 850 !important; }
[class*="st-key-edit_telefono_"] label { color: #67e8f9 !important; font-weight: 850 !important; }
[class*="st-key-edit_notas_"] label { color: #c4b5fd !important; font-weight: 850 !important; }
[class*="st-key-sum_abo_"] label { color: #fde68a !important; font-weight: 850 !important; }
[class*="st-key-edit_est_"] label { color: #d8b4fe !important; font-weight: 850 !important; }

[class*="st-key-producto_adicional_ficha_"] div[data-baseweb="select"],
[class*="st-key-cantidad_adicional_ficha_"] div[data-baseweb="input"],
[class*="st-key-edit_falla_"] textarea,
[class*="st-key-edit_novedad_"] textarea,
[class*="st-key-edit_costo_"] div[data-baseweb="input"],
[class*="st-key-edit_telefono_"] div[data-baseweb="input"],
[class*="st-key-edit_notas_"] textarea,
[class*="st-key-sum_abo_"] div[data-baseweb="input"],
[class*="st-key-edit_est_"] div[data-baseweb="select"] {
    background: #0c192a !important;
    border: 1px solid #475569 !important;
    border-radius: 10px !important;
}
[class*="st-key-cantidad_adicional_ficha_"] input,
[class*="st-key-edit_falla_"] textarea,
[class*="st-key-edit_novedad_"] textarea,
[class*="st-key-edit_costo_"] input,
[class*="st-key-edit_telefono_"] input,
[class*="st-key-edit_notas_"] textarea,
[class*="st-key-sum_abo_"] input {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}

/* Versión completa de las cápsulas: el fondo, el borde y el resplandor usan
   el color asignado a cada control, igual que PIN o contraseña. */
div[class*="st-key-producto_adicional_ficha_"],
div[class*="st-key-cantidad_adicional_ficha_"],
div[class*="st-key-edit_falla_"],
div[class*="st-key-edit_novedad_"],
div[class*="st-key-edit_costo_"],
div[class*="st-key-edit_telefono_"],
div[class*="st-key-edit_notas_"],
div[class*="st-key-sum_abo_"],
div[class*="st-key-edit_est_"] {
    padding: 8px 10px 10px !important;
    margin: 8px 0 !important;
    border-radius: 12px !important;
}
div[class*="st-key-producto_adicional_ficha_"] {
    border: 2px solid #38bdf8 !important;
    background: linear-gradient(145deg, #164e73, #0c304b) !important;
    box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-cantidad_adicional_ficha_"] {
    border: 2px solid #14b8a6 !important;
    background: linear-gradient(145deg, #115e59, #0b3736) !important;
    box-shadow: 0 0 0 2px rgba(20,184,166,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_falla_"] {
    border: 2px solid #ef4444 !important;
    background: linear-gradient(145deg, #641f2b, #35131d) !important;
    box-shadow: 0 0 0 2px rgba(239,68,68,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_novedad_"] {
    border: 2px solid #f97316 !important;
    background: linear-gradient(145deg, #713315, #3c1d0e) !important;
    box-shadow: 0 0 0 2px rgba(249,115,22,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_costo_"] {
    border: 2px solid #22c55e !important;
    background: linear-gradient(145deg, #14532d, #0b3020) !important;
    box-shadow: 0 0 0 2px rgba(34,197,94,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_telefono_"] {
    border: 2px solid #06b6d4 !important;
    background: linear-gradient(145deg, #164e63, #0c2e3b) !important;
    box-shadow: 0 0 0 2px rgba(6,182,212,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_notas_"] {
    border: 2px solid #8b5cf6 !important;
    background: linear-gradient(145deg, #4c1d95, #2e1065) !important;
    box-shadow: 0 0 0 2px rgba(139,92,246,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-sum_abo_"] {
    border: 2px solid #facc15 !important;
    background: linear-gradient(145deg, #713f12, #3b240c) !important;
    box-shadow: 0 0 0 2px rgba(250,204,21,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_est_"] {
    border: 2px solid #a78bfa !important;
    background: linear-gradient(145deg, #4c1d95, #2e1065) !important;
    box-shadow: 0 0 0 2px rgba(167,139,250,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}

/* Datos corregibles del cliente en el Banco de Reparación. */
[class*="st-key-edit_nombre_cliente_"] > div,
[class*="st-key-edit_cedula_cliente_"] > div {
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    border: 1px solid #334155 !important;
    border-radius: 14px !important;
    padding: 10px 12px 12px !important;
    margin: 0 0 12px 0 !important;
    box-shadow: 0 5px 14px rgba(8, 19, 33, .28) !important;
}
[class*="st-key-edit_nombre_cliente_"] > div { border-left: 4px solid #38bdf8 !important; }
[class*="st-key-edit_cedula_cliente_"] > div { border-left: 4px solid #facc15 !important; }
[class*="st-key-edit_nombre_cliente_"] label { color: #7dd3fc !important; font-weight: 850 !important; }
[class*="st-key-edit_cedula_cliente_"] label { color: #fde68a !important; font-weight: 850 !important; }
[class*="st-key-edit_nombre_cliente_"] div[data-baseweb="input"],
[class*="st-key-edit_cedula_cliente_"] div[data-baseweb="input"] {
    background: #0c192a !important;
    border: 1px solid #475569 !important;
    border-radius: 10px !important;
}
[class*="st-key-edit_nombre_cliente_"] input,
[class*="st-key-edit_cedula_cliente_"] input {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
div[class*="st-key-edit_nombre_cliente_"],
div[class*="st-key-edit_cedula_cliente_"] {
    padding: 8px 10px 10px !important;
    margin: 8px 0 !important;
    border-radius: 12px !important;
}
div[class*="st-key-edit_nombre_cliente_"] {
    border: 2px solid #38bdf8 !important;
    background: linear-gradient(145deg, #164e73, #0c304b) !important;
    box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_cedula_cliente_"] {
    border: 2px solid #facc15 !important;
    background: linear-gradient(145deg, #713f12, #3b240c) !important;
    box-shadow: 0 0 0 2px rgba(250,204,21,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}

/* Cápsulas completas del Módulo de Venta: cliente, productos, cobro y
   datos técnicos quedan diferenciados sin modificar el flujo de la venta. */
div[class*="st-key-v_ced_"],
div[class*="st-key-v_nom_"],
div[class*="st-key-v_tel_"],
div[class*="st-key-v_cod_busc_"],
div[class*="st-key-v_sel_nom_"],
div[class*="st-key-v_cant_num_"],
div[class*="st-key-edit_precio_"],
div[class*="st-key-v_txt_notas_"],
div[class*="st-key-v_num_recibido_"],
div[class*="st-key-v_imei1_input_"],
div[class*="st-key-v_imei2_input_"] {
    padding: 8px 10px 10px !important;
    margin: 6px 0 !important;
    border-radius: 12px !important;
    border: 2px solid #475569 !important;
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    box-shadow: 0 0 0 2px rgba(71,85,105,.14), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-v_ced_"],
div[class*="st-key-v_nom_"],
div[class*="st-key-v_tel_"] {
    border-color: #38bdf8 !important;
    background: linear-gradient(145deg, #164e73, #0c304b) !important;
    box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-v_cod_busc_"] { border-color: #06b6d4 !important; background: linear-gradient(145deg, #164e63, #0c2e3b) !important; }
div[class*="st-key-v_sel_nom_"] { border-color: #3b82f6 !important; background: linear-gradient(145deg, #1e3a8a, #172554) !important; }
div[class*="st-key-v_cant_num_"] { border-color: #14b8a6 !important; background: linear-gradient(145deg, #115e59, #0b3736) !important; }
div[class*="st-key-edit_precio_"] { border-color: #22c55e !important; background: linear-gradient(145deg, #14532d, #0b3020) !important; }
div[class*="st-key-v_txt_notas_"] { border-color: #8b5cf6 !important; background: linear-gradient(145deg, #4c1d95, #2e1065) !important; }
div[class*="st-key-v_num_recibido_"] { border-color: #facc15 !important; background: linear-gradient(145deg, #713f12, #3b240c) !important; }
div[class*="st-key-v_imei1_input_"],
div[class*="st-key-v_imei2_input_"] { border-color: #f97316 !important; background: linear-gradient(145deg, #713315, #3c1d0e) !important; }

/* Crédito integrado al Módulo de Venta. */
div[class*="st-key-v_modo_pago_"] {
    border: 2px solid #facc15 !important;
    background: linear-gradient(145deg, #713f12, #3b240c) !important;
    box-shadow: 0 0 0 2px rgba(250,204,21,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-v_modo_pago_"] label { color: #fde68a !important; font-weight: 900 !important; }
div[class*="st-key-v_modo_pago_"] div[data-baseweb="select"] {
    background: #0c192a !important;
    border: 1px solid #facc15 !important;
    border-radius: 10px !important;
}
div[class*="st-key-v_num_recibido_"] {
    border-color: #22c55e !important;
    background: linear-gradient(145deg, #14532d, #0b3020) !important;
}
div[class*="st-key-v_num_recibido_"] input { color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; }
div[class*="st-key-vp_tipo_"] ,
div[class*="st-key-vp_tipo_manual_"] {
    padding: 8px 10px 10px !important;
    margin: 6px 0 !important;
    border-radius: 12px !important;
    box-shadow: 0 0 0 2px rgba(71,85,105,.14), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-vp_tipo_"] {
    border: 2px solid #3b82f6 !important;
    background: linear-gradient(145deg, #1e3a8a, #172554) !important;
    box-shadow: 0 0 0 2px rgba(59,130,246,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-vp_tipo_manual_"] {
    border: 2px solid #f97316 !important;
    background: linear-gradient(145deg, #713315, #3c1d0e) !important;
    box-shadow: 0 0 0 2px rgba(249,115,22,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-vp_tipo_"] label { color: #bfdbfe !important; font-weight: 900 !important; }
div[class*="st-key-vp_tipo_manual_"] label { color: #fed7aa !important; font-weight: 900 !important; }
div[class*="st-key-vp_tipo_"] div[data-baseweb="select"] {
    background: #0c192a !important;
    border: 1px solid #60a5fa !important;
    border-radius: 10px !important;
}
div[class*="st-key-vp_tipo_manual_"] input {
    background: #0c192a !important;
    border: 1px solid #fb923c !important;
    border-radius: 10px !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
div[class*="st-key-vp_tipo_manual_"] input::placeholder {
    color: #fed7aa !important;
    -webkit-text-fill-color: #fed7aa !important;
}
div[class*="st-key-v_fecha_vencimiento_"] {
    border: 2px solid #f97316 !important;
    background: linear-gradient(145deg, #713315, #3c1d0e) !important;
    border-radius: 12px !important;
    padding: 8px 10px 10px !important;
    box-shadow: 0 0 0 2px rgba(249,115,22,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-v_fecha_vencimiento_"] label { color: #fed7aa !important; font-weight: 900 !important; }
div[class*="st-key-v_fecha_vencimiento_"] input {
    background: #0c192a !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border-radius: 10px !important;
}
div[data-testid="stExpander"]:has(.credito-panel-titulo) {
    background: linear-gradient(145deg, #172554, #111827) !important;
    border: 2px solid #8b5cf6 !important;
    border-radius: 18px !important;
    box-shadow: 0 0 18px rgba(139,92,246,.35) !important;
}
.credito-panel-titulo {
    display: block;
    margin: 0 0 10px;
    padding: 10px 14px;
    border-radius: 999px;
    background: linear-gradient(135deg, #7c3aed, #4c1d95);
    border: 2px solid #c4b5fd;
    color: #ffffff;
    font-weight: 950;
    letter-spacing: .02em;
    box-shadow: 0 0 12px rgba(139,92,246,.45);
}
.credito-recordatorio {
    display: inline-block;
    margin: 8px 0 12px;
    padding: 9px 14px;
    border-radius: 999px;
    background: linear-gradient(135deg, #16a34a, #166534);
    border: 2px solid #86efac;
    color: #ffffff !important;
    font-weight: 900;
    text-decoration: none !important;
    box-shadow: 0 0 12px rgba(34,197,94,.35);
}
.credito-recordatorio:hover { filter: brightness(1.12); }
div[class*="st-key-venta_busqueda_credito_"] > div,
div[class*="st-key-venta_filtro_estado_credito_"] > div,
div[class*="st-key-venta_credito_seleccionado_"] > div,
div[class*="st-key-venta_abono_credito_"] > div {
    border: 2px solid #8b5cf6 !important;
    background: linear-gradient(145deg, #312e81, #1e1b4b) !important;
    border-radius: 12px !important;
    padding: 8px 10px 10px !important;
}
div[class*="st-key-venta_busqueda_credito_"] label,
div[class*="st-key-venta_filtro_estado_credito_"] label,
div[class*="st-key-venta_credito_seleccionado_"] label,
div[class*="st-key-venta_abono_credito_"] label { color: #ddd6fe !important; font-weight: 900 !important; }

div[class*="st-key-v_ced_"] input,
div[class*="st-key-v_nom_"] input,
div[class*="st-key-v_tel_"] input,
div[class*="st-key-v_cod_busc_"] input,
div[class*="st-key-v_sel_nom_"] div[data-baseweb="select"],
div[class*="st-key-v_cant_num_"] input,
div[class*="st-key-edit_precio_"] input,
div[class*="st-key-v_txt_notas_"] textarea,
div[class*="st-key-v_num_recibido_"] input,
div[class*="st-key-v_imei1_input_"] input,
div[class*="st-key-v_imei2_input_"] input {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    background: #0c192a !important;
    border-radius: 10px !important;
}
div[class*="st-key-v_ced_"] input,
div[class*="st-key-v_nom_"] input,
div[class*="st-key-v_tel_"] input { border-color: #38bdf8 !important; }
div[class*="st-key-v_cod_busc_"] input { border-color: #06b6d4 !important; }
div[class*="st-key-v_sel_nom_"] div[data-baseweb="select"] { border-color: #3b82f6 !important; }
div[class*="st-key-v_cant_num_"] input { border-color: #14b8a6 !important; }
div[class*="st-key-edit_precio_"] input { border-color: #22c55e !important; }
div[class*="st-key-v_txt_notas_"] textarea { border-color: #8b5cf6 !important; }
div[class*="st-key-v_num_recibido_"] input { border-color: #facc15 !important; }
div[class*="st-key-v_imei1_input_"] input,
div[class*="st-key-v_imei2_input_"] input { border-color: #f97316 !important; }

div[class*="st-key-v_btn_procesar_venta"] button {
    background: linear-gradient(135deg, #15803d, #22c55e) !important;
    color: #f0fdf4 !important;
    border: 2px solid #86efac !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
    box-shadow: 0 0 0 2px rgba(34,197,94,.16), 0 6px 16px rgba(34,197,94,.24) !important;
}

/* Cápsulas completas de Crear Orden de Servicio, con el mismo acabado visual
   aplicado recientemente al Banco de Reparación y al Módulo de Venta. */
div[class*="st-key-t_ced_"],
div[class*="st-key-t_cli_"],
div[class*="st-key-t_tel_"],
div[class*="st-key-t_dir_"],
div[class*="st-key-t_fa_"],
div[class*="st-key-modelo_eq_"],
div[class*="st-key-marca_manual_"],
div[class*="st-key-modelo_manual_"],
div[class*="st-key-t_im_"],
div[class*="st-key-t_cos_"],
div[class*="st-key-t_abo_"],
div[class*="st-key-material_select_"],
div[class*="st-key-material_cantidad_"],
div[class*="st-key-t_not_"] {
    padding: 8px 10px 10px !important;
    margin: 8px 0 !important;
    border-radius: 12px !important;
    border: 2px solid #475569 !important;
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    box-shadow: 0 0 0 2px rgba(71,85,105,.14), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-t_ced_"],
div[class*="st-key-t_cli_"],
div[class*="st-key-t_tel_"],
div[class*="st-key-t_dir_"] {
    border-color: #38bdf8 !important;
    background: linear-gradient(145deg, #164e73, #0c304b) !important;
    box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-t_fa_"] { border-color: #ef4444 !important; background: linear-gradient(145deg, #641f2b, #35131d) !important; box-shadow: 0 0 0 2px rgba(239,68,68,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-modelo_eq_"],
div[class*="st-key-modelo_manual_"] { border-color: #a78bfa !important; background: linear-gradient(145deg, #4c1d95, #2e1065) !important; box-shadow: 0 0 0 2px rgba(167,139,250,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-marca_manual_"] { border-color: #60a5fa !important; background: linear-gradient(145deg, #1e3a8a, #172554) !important; box-shadow: 0 0 0 2px rgba(96,165,250,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-t_im_"] { border-color: #f97316 !important; background: linear-gradient(145deg, #713315, #3c1d0e) !important; box-shadow: 0 0 0 2px rgba(249,115,22,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-t_cos_"] { border-color: #22c55e !important; background: linear-gradient(145deg, #14532d, #0b3020) !important; box-shadow: 0 0 0 2px rgba(34,197,94,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-t_abo_"] { border-color: #facc15 !important; background: linear-gradient(145deg, #713f12, #3b240c) !important; box-shadow: 0 0 0 2px rgba(250,204,21,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-material_select_"] { border-color: #38bdf8 !important; background: linear-gradient(145deg, #164e73, #0c304b) !important; box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-material_cantidad_"] { border-color: #14b8a6 !important; background: linear-gradient(145deg, #115e59, #0b3736) !important; box-shadow: 0 0 0 2px rgba(20,184,166,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-t_not_"] { border-color: #8b5cf6 !important; background: linear-gradient(145deg, #4c1d95, #2e1065) !important; box-shadow: 0 0 0 2px rgba(139,92,246,.16), 0 8px 20px rgba(0,0,0,.20) !important; }

div[class*="st-key-t_ced_"] input,
div[class*="st-key-t_cli_"] input,
div[class*="st-key-t_tel_"] input,
div[class*="st-key-t_dir_"] input,
div[class*="st-key-t_fa_"] textarea,
div[class*="st-key-modelo_eq_"] div[data-baseweb="select"],
div[class*="st-key-marca_manual_"] input,
div[class*="st-key-modelo_manual_"] input,
div[class*="st-key-t_im_"] input,
div[class*="st-key-t_cos_"] input,
div[class*="st-key-t_abo_"] input,
div[class*="st-key-material_select_"] div[data-baseweb="select"],
div[class*="st-key-material_cantidad_"] input,
div[class*="st-key-t_not_"] input {
    background: #0c192a !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border-radius: 10px !important;
}

/* Cliente frecuente en Registrar Orden de Servicio. */
div[class*="st-key-select_cli_directo_"] {
    padding: 8px 10px 10px !important;
    margin: 8px 0 !important;
    border: 2px solid #f59e0b !important;
    border-radius: 12px !important;
    background: linear-gradient(145deg, #713f12, #3b240c) !important;
    box-shadow: 0 0 0 2px rgba(245,158,11,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-select_cli_directo_"] div[data-baseweb="select"] {
    background: #0c192a !important;
    border: 2px solid #facc15 !important;
    border-radius: 10px !important;
    color: #ffffff !important;
}
div[class*="st-key-select_cli_directo_"] div,
div[class*="st-key-select_cli_directo_"] span {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
div[class*="st-key-btn_cargar_datos_"] button {
    background: linear-gradient(135deg, #b45309, #f59e0b) !important;
    color: #fffbeb !important;
    border: 2px solid #fcd34d !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
    box-shadow: 0 0 0 2px rgba(245,158,11,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}

/* Cápsulas completas del Módulo de Inventario. */
div[class*="st-key-inv_busq_input"],
div[class*="st-key-inv_producto_edicion"],
div[class*="st-key-ficha_codigo_"],
div[class*="st-key-ficha_nombre_"],
div[class*="st-key-ficha_compra_"],
div[class*="st-key-ficha_venta_"],
div[class*="st-key-ficha_stock_"],
div[class*="st-key-ficha_proveedor_"],
div[class*="st-key-ficha_categoria_"],
div[class*="st-key-inv_cod"],
div[class*="st-key-inv_nom"],
div[class*="st-key-inv_com"],
div[class*="st-key-inv_ven"],
div[class*="st-key-inv_stk"],
div[class*="st-key-inv_prov"],
div[class*="st-key-inv_cat"],
div[class*="st-key-uploader_inventario_general"] {
    padding: 8px 10px 10px !important;
    margin: 7px 0 !important;
    border-radius: 12px !important;
    border: 2px solid #475569 !important;
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    box-shadow: 0 0 0 2px rgba(71,85,105,.14), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-inv_busq_input"] { border-color: #38bdf8 !important; background: linear-gradient(145deg, #164e73, #0c304b) !important; box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-inv_producto_edicion"] { border-color: #a78bfa !important; background: linear-gradient(145deg, #4c1d95, #2e1065) !important; box-shadow: 0 0 0 2px rgba(167,139,250,.16), 0 8px 20px rgba(0,0,0,.20) !important; }
div[class*="st-key-ficha_codigo_"],
div[class*="st-key-inv_cod"] { border-color: #06b6d4 !important; background: linear-gradient(145deg, #164e63, #0c2e3b) !important; }
div[class*="st-key-ficha_nombre_"],
div[class*="st-key-inv_nom"] { border-color: #8b5cf6 !important; background: linear-gradient(145deg, #4c1d95, #2e1065) !important; }
div[class*="st-key-ficha_compra_"],
div[class*="st-key-inv_com"] { border-color: #f97316 !important; background: linear-gradient(145deg, #713315, #3c1d0e) !important; }
div[class*="st-key-ficha_venta_"],
div[class*="st-key-inv_ven"] { border-color: #22c55e !important; background: linear-gradient(145deg, #14532d, #0b3020) !important; }
div[class*="st-key-ficha_stock_"],
div[class*="st-key-inv_stk"] { border-color: #14b8a6 !important; background: linear-gradient(145deg, #115e59, #0b3736) !important; }
div[class*="st-key-ficha_proveedor_"],
div[class*="st-key-inv_prov"] { border-color: #3b82f6 !important; background: linear-gradient(145deg, #1e3a8a, #172554) !important; }
div[class*="st-key-ficha_categoria_"],
div[class*="st-key-inv_cat"] { border-color: #ec4899 !important; background: linear-gradient(145deg, #831843, #500724) !important; }
div[class*="st-key-uploader_inventario_general"] { border-color: #facc15 !important; background: linear-gradient(145deg, #713f12, #3b240c) !important; }

div[class*="st-key-inv_busq_input"] input,
div[class*="st-key-inv_producto_edicion"] div[data-baseweb="select"],
div[class*="st-key-ficha_codigo_"] input,
div[class*="st-key-ficha_nombre_"] input,
div[class*="st-key-ficha_compra_"] input,
div[class*="st-key-ficha_venta_"] input,
div[class*="st-key-ficha_stock_"] input,
div[class*="st-key-ficha_proveedor_"] input,
div[class*="st-key-ficha_categoria_"] input,
div[class*="st-key-inv_cod"] input,
div[class*="st-key-inv_nom"] input,
div[class*="st-key-inv_com"] input,
div[class*="st-key-inv_ven"] input,
div[class*="st-key-inv_stk"] input,
div[class*="st-key-inv_prov"] input,
div[class*="st-key-inv_cat"] input {
    background: #0c192a !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border-radius: 10px !important;
}

div[class*="st-key-inv_btn_guardar"] button,
div[class*="st-key-ficha_guardar_"] button {
    background: linear-gradient(135deg, #15803d, #22c55e) !important;
    color: #f0fdf4 !important;
    border: 2px solid #86efac !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
}
div[class*="st-key-inv_btn_act"] button,
div[class*="st-key-inv_btn_cargar"] button {
    background: linear-gradient(135deg, #075985, #0284c7) !important;
    color: #e0f2fe !important;
    border: 2px solid #38bdf8 !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
}
div[class*="st-key-inv_btn_limp"] button { background: #334155 !important; color: #e2e8f0 !important; border: 2px solid #94a3b8 !important; border-radius: 999px !important; font-weight: 900 !important; }
div[class*="st-key-inv_btn_eliminar"] button,
div[class*="st-key-ficha_eliminar_"] button { background: linear-gradient(135deg, #991b1b, #dc2626) !important; color: #fee2e2 !important; border: 2px solid #f87171 !important; border-radius: 999px !important; font-weight: 900 !important; }

/* Cápsulas completas del Historial de Ventas. */
div[class*="st-key-hist_fecha_desde"],
div[class*="st-key-hist_fecha_hasta"],
div[class*="st-key-hist_busqueda_ventas"],
div[class*="st-key-hist_venta_seleccionada"] {
    padding: 8px 10px 10px !important;
    margin: 7px 0 !important;
    border-radius: 12px !important;
    border: 2px solid #475569 !important;
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    box-shadow: 0 0 0 2px rgba(71,85,105,.14), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-hist_fecha_desde"],
div[class*="st-key-hist_fecha_hasta"] {
    border-color: #38bdf8 !important;
    background: linear-gradient(145deg, #164e73, #0c304b) !important;
    box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-hist_busqueda_ventas"] {
    border-color: #a78bfa !important;
    background: linear-gradient(145deg, #4c1d95, #2e1065) !important;
    box-shadow: 0 0 0 2px rgba(167,139,250,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-hist_venta_seleccionada"] {
    border-color: #14b8a6 !important;
    background: linear-gradient(145deg, #115e59, #0b3736) !important;
    box-shadow: 0 0 0 2px rgba(20,184,166,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-hist_fecha_desde"] label,
div[class*="st-key-hist_fecha_hasta"] label { color: #7dd3fc !important; font-weight: 850 !important; }
div[class*="st-key-hist_busqueda_ventas"] label { color: #c4b5fd !important; font-weight: 850 !important; }
div[class*="st-key-hist_venta_seleccionada"] label { color: #5eead4 !important; font-weight: 850 !important; }
div[class*="st-key-hist_fecha_desde"] input,
div[class*="st-key-hist_fecha_hasta"] input,
div[class*="st-key-hist_busqueda_ventas"] input,
div[class*="st-key-hist_venta_seleccionada"] div[data-baseweb="select"] {
    background: #0c192a !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border-radius: 10px !important;
}
div[class*="st-key-hist_reimprimir_venta"] button {
    background: linear-gradient(135deg, #075985, #0284c7) !important;
    color: #e0f2fe !important;
    border: 2px solid #38bdf8 !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
    box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-descargar_historial_ventas"] button {
    background: linear-gradient(135deg, #713f12, #d97706) !important;
    color: #fffbeb !important;
    border: 2px solid #facc15 !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
    box-shadow: 0 0 0 2px rgba(250,204,21,.16), 0 6px 16px rgba(0,0,0,.18) !important;
}

/* Filtros encapsulados del módulo Servicios / Banco de Reparación. */
div[class*="st-key-filtro_numero_orden"],
div[class*="st-key-filtro_nombre_cliente"],
div[class*="st-key-filtro_cedula_cliente"] {
    padding: 8px 10px 10px !important;
    margin: 7px 0 !important;
    border-radius: 12px !important;
    border: 2px solid #475569 !important;
    background: linear-gradient(145deg, #10233a, #0c1b2e) !important;
    box-shadow: 0 0 0 2px rgba(71,85,105,.14), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-filtro_numero_orden"] {
    border-color: #38bdf8 !important;
    background: linear-gradient(145deg, #164e73, #0c304b) !important;
    box-shadow: 0 0 0 2px rgba(56,189,248,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-filtro_nombre_cliente"] {
    border-color: #a78bfa !important;
    background: linear-gradient(145deg, #4c1d95, #2e1065) !important;
    box-shadow: 0 0 0 2px rgba(167,139,250,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-filtro_cedula_cliente"] {
    border-color: #f59e0b !important;
    background: linear-gradient(145deg, #713f12, #3b240c) !important;
    box-shadow: 0 0 0 2px rgba(245,158,11,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-filtro_numero_orden"] label { color: #7dd3fc !important; font-weight: 850 !important; }
div[class*="st-key-filtro_nombre_cliente"] label { color: #c4b5fd !important; font-weight: 850 !important; }
div[class*="st-key-filtro_cedula_cliente"] label { color: #fde68a !important; font-weight: 850 !important; }
div[class*="st-key-filtro_numero_orden"] input,
div[class*="st-key-filtro_nombre_cliente"] input,
div[class*="st-key-filtro_cedula_cliente"] input {
    background: #0c192a !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border-radius: 10px !important;
}

/* Organización visual de Registrar Nueva Orden de Servicio. Mantiene el DOM
   y la lógica intactos, pero separa cada etapa del flujo como una tarjeta. */
[class*="st-key-orden_bloque_principal_"] {
    background: linear-gradient(145deg, rgba(16,35,58,.72), rgba(8,19,33,.72)) !important;
    border: 1px solid #2a3c54 !important;
    border-radius: 16px !important;
    padding: 8px !important;
    margin: 12px 0 16px !important;
}
[class*="st-key-orden_bloque_principal_"] > div[data-testid="stHorizontalBlock"] {
    gap: 14px !important;
    align-items: flex-start !important;
}
[class*="st-key-orden_bloque_principal_"] > div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
    background: rgba(12,25,42,.72) !important;
    border: 1px solid rgba(71,85,105,.72) !important;
    border-radius: 14px !important;
    padding: 12px 12px 6px !important;
    min-height: 100% !important;
}
[class*="st-key-orden_seccion_materiales_"] ,
[class*="st-key-orden_seccion_seguridad_"] ,
[class*="st-key-orden_seccion_firma_"] ,
[class*="st-key-orden_seccion_final_"] {
    background: linear-gradient(145deg, rgba(16,35,58,.94), rgba(12,25,42,.94)) !important;
    border: 1px solid #2a3c54 !important;
    border-radius: 16px !important;
    padding: 14px !important;
    margin: 14px 0 !important;
    box-shadow: 0 8px 22px rgba(0,0,0,.16) !important;
}
[class*="st-key-orden_seccion_materiales_"] { border-top: 3px solid #38bdf8 !important; }
[class*="st-key-orden_seccion_seguridad_"] { border-top: 3px solid #a78bfa !important; }
[class*="st-key-orden_seccion_firma_"] { border-top: 3px solid #f59e0b !important; }
[class*="st-key-orden_seccion_final_"] { border-top: 3px solid #22c55e !important; }

/* Aplicación directa a los bloques reales del formulario. */
div[data-testid="stHorizontalBlock"]:has([class*="st-key-t_ced_"]) {
    gap: 14px !important;
    align-items: flex-start !important;
    padding: 8px !important;
    margin: 10px 0 16px !important;
    border: 1px solid #2a3c54 !important;
    border-radius: 16px !important;
    background: linear-gradient(145deg, rgba(16,35,58,.72), rgba(8,19,33,.72)) !important;
}
div[data-testid="stHorizontalBlock"]:has([class*="st-key-t_ced_"]) > div[data-testid="column"] {
    background: rgba(12,25,42,.72) !important;
    border: 1px solid rgba(71,85,105,.72) !important;
    border-radius: 14px !important;
    padding: 12px 12px 6px !important;
}
div[data-testid="stHorizontalBlock"]:has([class*="st-key-material_select_"]) {
    gap: 12px !important;
    padding: 8px !important;
    margin: 4px 0 10px !important;
    border-radius: 12px !important;
    background: rgba(8,19,33,.42) !important;
}
div[data-testid="stHorizontalBlock"]:has([class*="st-key-t_pat_"]) {
    gap: 14px !important;
    align-items: flex-start !important;
    padding: 8px !important;
    border-radius: 12px !important;
    background: rgba(49,46,129,.16) !important;
}
div[data-testid="stHorizontalBlock"]:has([class*="st-key-signature_pad_"]) {
    gap: 14px !important;
    align-items: flex-start !important;
    padding: 8px !important;
    border-radius: 12px !important;
    background: rgba(245,158,11,.10) !important;
}
@media (max-width: 900px) {
    div[data-testid="stHorizontalBlock"]:has([class*="st-key-t_ced_"]) {
        padding: 6px !important;
        gap: 8px !important;
    }
    div[data-testid="stHorizontalBlock"]:has([class*="st-key-t_ced_"]) > div[data-testid="column"] {
        padding: 8px 7px 4px !important;
    }
}

/* Banco de Reparación: comunicación y evidencias en una fila equilibrada. */
div[data-testid="stHorizontalBlock"]:has([class*="st-key-ver_evidencias_"]) {
    gap: 12px !important;
    align-items: flex-start !important;
    margin: 4px 0 14px !important;
}
div[data-testid="stHorizontalBlock"]:has([class*="st-key-ver_evidencias_"]) > div[data-testid="column"],
div[data-testid="stHorizontalBlock"]:has([class*="st-key-cargar_evidencias_"]) > div[data-testid="column"] {
    background: rgba(8,19,33,.42) !important;
    border: 1px solid #2a3c54 !important;
    border-radius: 12px !important;
    padding: 8px !important;
}

/* Zona inferior: patrón a la izquierda y firma/estado/abono a la derecha. */
div[data-testid="stHorizontalBlock"]:has([class*="st-key-pattern_edit_"]) {
    gap: 16px !important;
    align-items: flex-start !important;
    margin: 16px 0 14px !important;
}
div[data-testid="stHorizontalBlock"]:has([class*="st-key-pattern_edit_"]) > div[data-testid="column"] {
    background: linear-gradient(145deg, rgba(16,35,58,.72), rgba(8,19,33,.72)) !important;
    border: 1px solid #2a3c54 !important;
    border-radius: 14px !important;
    padding: 12px !important;
    min-height: 100% !important;
}
div[data-testid="stHorizontalBlock"]:has([class*="st-key-edit_est_"]) {
    margin-top: 10px !important;
}
.val-subtotal,
.val-total {
    font-family: Consolas, "Courier New", monospace !important;
    color: #72e0b7 !important;
    font-weight: 800 !important;
}
.val-subtotal { font-size: 18px !important; }
.val-total { font-size: 26px !important; }

/* Pestañas: inactivas gris azulado, activa cian como en CustomTkinter */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px !important;
    background: rgba(8,19,33,.90) !important;
    border: 1px solid rgba(42,60,84,.78) !important;
    border-radius: 14px !important;
    padding: 8px !important;
    box-shadow: 0 8px 26px rgba(0,0,0,.14);
}
.stTabs [data-baseweb="tab"] {
    height: 42px !important;
    padding: 0 14px !important;
    border-radius: 10px !important;
    color: var(--dc-muted) !important;
    background: #17263b !important;
    font-weight: 700 !important;
    transition: all .16s ease;
}
.stTabs [data-baseweb="tab"] p,
.stTabs [data-baseweb="tab"] span,
.stTabs [data-baseweb="tab"] div,
.stTabs [data-baseweb="tab"] * {
    color: var(--dc-muted) !important;
    -webkit-text-fill-color: var(--dc-muted) !important;
    font-weight: 700 !important;
}
.stTabs [data-baseweb="tab"][aria-selected="true"] {
    background: linear-gradient(135deg, var(--dc-cyan), var(--dc-cyan-strong)) !important;
    color: #071521 !important;
    box-shadow: 0 5px 16px rgba(39,185,200,.18);
}
.stTabs [data-baseweb="tab"][aria-selected="true"] p,
.stTabs [data-baseweb="tab"][aria-selected="true"] span,
.stTabs [data-baseweb="tab"][aria-selected="true"] div,
.stTabs [data-baseweb="tab"][aria-selected="true"] * {
    color: #071521 !important;
    -webkit-text-fill-color: #071521 !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background: transparent !important;
}

/* Pestañas del Banco de Reparación: cada categoría conserva su color de estado.
   El selector identifica el grupo de cinco pestañas y evita modificar las
   pestañas principales de Ventas, Inventario y Configuración. */
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(1) {
    background: linear-gradient(135deg, #5b202b, #8f3342) !important;
    color: #ffb0b8 !important;
    border: 1px solid #ed6573 !important;
}
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(2) {
    background: linear-gradient(135deg, #123e52, #176a78) !important;
    color: #9bf3f7 !important;
    border: 1px solid #4bd0dc !important;
}
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(3) {
    background: linear-gradient(135deg, #124d3c, #167451) !important;
    color: #8be8c5 !important;
    border: 1px solid #1cab7a !important;
}
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(4) {
    background: linear-gradient(135deg, #352064, #563795) !important;
    color: #d8c9ff !important;
    border: 1px solid #a78bfa !important;
}
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(5) {
    background: linear-gradient(135deg, #263244, #3a4a61) !important;
    color: #e2e8f0 !important;
    border: 1px solid #94a3b8 !important;
}
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(1) p,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(1) span,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(1) div,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(1) *,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(2) p,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(2) span,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(2) div,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(2) *,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(3) p,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(3) span,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(3) div,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(3) *,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(4) p,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(4) span,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(4) div,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(4) *,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(5) p,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(5) span,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(5) div,
.stTabs:has([data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab"]:nth-child(5) * {
    -webkit-text-fill-color: currentColor !important;
    font-weight: 800 !important;
}

/* Respaldo compatible con versiones de navegador que no aplican :has(). */
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(1) { background:#5b202b !important; border:1px solid #ed6573 !important; }
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(2) { background:#123e52 !important; border:1px solid #4bd0dc !important; }
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(3) { background:#124d3c !important; border:1px solid #1cab7a !important; }
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(4) { background:#352064 !important; border:1px solid #a78bfa !important; }
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(5) { background:#263244 !important; border:1px solid #94a3b8 !important; }
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(1) *,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(2) *,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(3) *,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(4) *,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(5) * {
    font-weight:800 !important;
    -webkit-text-fill-color:currentColor !important;
}

/* Color del texto: Streamlit aplica reglas internas a p/span/div, por eso se
   fuerzan aquí los colores de todos los elementos que contienen cada etiqueta. */
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(1),
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(1) p,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(1) span,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(1) div,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(1) * {
    color:#ffb0b8 !important;
    -webkit-text-fill-color:#ffb0b8 !important;
    font-weight:900 !important;
    text-shadow:0 0 8px rgba(237,101,115,.28);
}
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(2),
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(2) p,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(2) span,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(2) div,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(2) * {
    color:#9bf3f7 !important;
    -webkit-text-fill-color:#9bf3f7 !important;
    font-weight:900 !important;
    text-shadow:0 0 8px rgba(75,208,220,.28);
}
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(3),
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(3) p,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(3) span,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(3) div,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(3) * {
    color:#8be8c5 !important;
    -webkit-text-fill-color:#8be8c5 !important;
    font-weight:900 !important;
    text-shadow:0 0 8px rgba(28,171,122,.28);
}
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(4),
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(4) p,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(4) span,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(4) div,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(4) * {
    color:#d8c9ff !important;
    -webkit-text-fill-color:#d8c9ff !important;
    font-weight:900 !important;
    text-shadow:0 0 8px rgba(167,139,250,.28);
}
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(5),
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(5) p,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(5) span,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(5) div,
.stTabs [data-baseweb="tab-list"] > button[data-baseweb="tab"]:nth-of-type(5) * {
    color:#e2e8f0 !important;
    -webkit-text-fill-color:#e2e8f0 !important;
    font-weight:900 !important;
    text-shadow:0 0 8px rgba(148,163,184,.22);
}

/* Formato final tipo cápsula, igual a las etiquetas de estado de las órdenes. */
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(1),
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(2),
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(3),
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(4),
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5) {
    min-height:44px !important;
    padding:0 18px !important;
    margin:0 3px !important;
    border-radius:999px !important;
    background:#101b2b !important;
    color:#ffffff !important;
    border:2px solid #64748b !important;
    box-shadow:0 0 10px rgba(100,116,139,.25), inset 0 0 10px rgba(255,255,255,.025) !important;
    font-size:14px !important;
    font-weight:900 !important;
    letter-spacing:.01em !important;
}
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(1) { border-color:#ed6573 !important; box-shadow:0 0 12px rgba(237,101,115,.65), inset 0 0 10px rgba(237,101,115,.12) !important; }
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(2) { border-color:#347ff0 !important; box-shadow:0 0 12px rgba(52,127,240,.65), inset 0 0 10px rgba(52,127,240,.12) !important; }
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(3) { border-color:#1cab7a !important; box-shadow:0 0 12px rgba(28,171,122,.65), inset 0 0 10px rgba(28,171,122,.12) !important; }
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(4) { border-color:#a78bfa !important; box-shadow:0 0 12px rgba(167,139,250,.65), inset 0 0 10px rgba(167,139,250,.12) !important; }
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5) { border-color:#94a3b8 !important; box-shadow:0 0 12px rgba(148,163,184,.5), inset 0 0 10px rgba(148,163,184,.1) !important; }
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"]:is(:hover,:focus,:active),
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"][aria-selected="true"] {
    background:#17263b !important;
    color:#ffffff !important;
}
.stTabs:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(5)):not(:has([data-baseweb="tab-list"] > [data-baseweb="tab"]:nth-child(6))) [data-baseweb="tab-list"] > [data-baseweb="tab"] * {
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}

/* Los filtros de Servicios usan botones para permitir cápsulas reales y no
   depender de la estructura interna de st.tabs. */
div.stButton > button[kind="secondary"],
div.stButton > button[kind="primary"] {
    border-radius:999px !important;
    min-height:44px !important;
    padding:0 14px !important;
    font-size:13px !important;
    font-weight:900 !important;
    letter-spacing:.01em !important;
}
.st-key-barra_filtros_servicios div[data-testid="column"] button {
    width:auto !important;
    min-width:138px !important;
    margin:0 auto !important;
    padding:0 13px !important;
    border-radius:999px !important;
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
    border-width:2px !important;
    box-shadow:0 0 10px rgba(255,255,255,.12) !important;
}
.st-key-barra_filtros_servicios div[data-testid="column"]:nth-child(1) button {
    background:#8f3342 !important; border-color:#ed6573 !important;
    box-shadow:0 0 13px rgba(237,101,115,.55) !important;
}
.st-key-barra_filtros_servicios div[data-testid="column"]:nth-child(2) button {
    background:#176a78 !important; border-color:#4bd0dc !important;
    box-shadow:0 0 13px rgba(75,208,220,.55) !important;
}
.st-key-barra_filtros_servicios div[data-testid="column"]:nth-child(3) button {
    background:#167451 !important; border-color:#1cab7a !important;
    box-shadow:0 0 13px rgba(28,171,122,.55) !important;
}
.st-key-barra_filtros_servicios div[data-testid="column"]:nth-child(4) button {
    background:#563795 !important; border-color:#a78bfa !important;
    box-shadow:0 0 13px rgba(167,139,250,.55) !important;
}
.st-key-barra_filtros_servicios div[data-testid="column"]:nth-child(5) button {
    background:#3a4a61 !important; border-color:#94a3b8 !important;
    box-shadow:0 0 13px rgba(148,163,184,.45) !important;
}
.st-key-barra_filtros_servicios div[data-testid="column"] button p,
.st-key-barra_filtros_servicios div[data-testid="column"] button span,
.st-key-barra_filtros_servicios div[data-testid="column"] button * {
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}
/* Streamlit asigna la clase st-key-* a cada widget con clave; esta vía es
   más directa que intentar localizar el botón dentro de las columnas. */
.st-key-filtro_servicios_proceso button,
.st-key-filtro_servicios_reparadas button,
.st-key-filtro_servicios_entregadas button,
.st-key-filtro_servicios_garantias button,
.st-key-filtro_servicios_todas button {
    width:auto !important;
    min-width:0 !important;
    max-width:180px !important;
    margin-left:auto !important;
    margin-right:auto !important;
    border-radius:999px !important;
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}
.st-key-filtro_servicios_proceso button { background:#8f3342 !important; border:2px solid #ed6573 !important; }
.st-key-filtro_servicios_reparadas button { background:#176a78 !important; border:2px solid #4bd0dc !important; }
.st-key-filtro_servicios_entregadas button { background:#167451 !important; border:2px solid #1cab7a !important; }
.st-key-filtro_servicios_garantias button { background:#563795 !important; border:2px solid #a78bfa !important; }
.st-key-filtro_servicios_todas button { background:#3a4a61 !important; border:2px solid #94a3b8 !important; }
.st-key-filtro_servicios_proceso button *,
.st-key-filtro_servicios_reparadas button *,
.st-key-filtro_servicios_entregadas button *,
.st-key-filtro_servicios_garantias button *,
.st-key-filtro_servicios_todas button * {
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}
/* Compatibilidad con Streamlit que no expone las clases st-key-* en el DOM. */
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) {
    justify-content:flex-start !important;
    gap:6px !important;
}
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"] {
    flex:0 0 auto !important;
    width:auto !important;
    min-width:0 !important;
    padding-left:0 !important;
    padding-right:0 !important;
}
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"] button[data-testid^="stBaseButton"] {
    width:auto !important;
    min-width:0 !important;
    max-width:154px !important;
    margin:0 !important;
    padding:0 10px !important;
    border-radius:999px !important;
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"]:nth-child(1) button[data-testid^="stBaseButton"] { background:#8f3342 !important; border:2px solid #ed6573 !important; }
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"]:nth-child(2) button[data-testid^="stBaseButton"] { background:#176a78 !important; border:2px solid #4bd0dc !important; }
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"]:nth-child(3) button[data-testid^="stBaseButton"] { background:#167451 !important; border:2px solid #1cab7a !important; }
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"]:nth-child(4) button[data-testid^="stBaseButton"] { background:#563795 !important; border:2px solid #a78bfa !important; }
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"]:nth-child(5) button[data-testid^="stBaseButton"] { background:#3a4a61 !important; border:2px solid #94a3b8 !important; }
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="column"]:nth-child(5)) > div[data-testid="column"] button[data-testid^="stBaseButton"] * {
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}
/* Fila horizontal actual: los botones ya no están dentro de columnas. */
.st-key-barra_filtros_servicios > div:nth-child(1) button,
.st-key-barra_filtros_servicios > div:nth-child(2) button,
.st-key-barra_filtros_servicios > div:nth-child(3) button,
.st-key-barra_filtros_servicios > div:nth-child(4) button,
.st-key-barra_filtros_servicios > div:nth-child(5) button {
    width:auto !important;
    min-width:0 !important;
    max-width:170px !important;
    border-radius:999px !important;
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
    border-width:2px !important;
}
.st-key-barra_filtros_servicios > div:nth-child(1) button { background:#8f3342 !important; border-color:#ed6573 !important; box-shadow:0 0 13px rgba(237,101,115,.55) !important; }
.st-key-barra_filtros_servicios > div:nth-child(2) button { background:#176a78 !important; border-color:#4bd0dc !important; box-shadow:0 0 13px rgba(75,208,220,.55) !important; }
.st-key-barra_filtros_servicios > div:nth-child(3) button { background:#167451 !important; border-color:#1cab7a !important; box-shadow:0 0 13px rgba(28,171,122,.55) !important; }
.st-key-barra_filtros_servicios > div:nth-child(4) button { background:#563795 !important; border-color:#a78bfa !important; box-shadow:0 0 13px rgba(167,139,250,.55) !important; }
.st-key-barra_filtros_servicios > div:nth-child(5) button { background:#3a4a61 !important; border-color:#94a3b8 !important; box-shadow:0 0 13px rgba(148,163,184,.45) !important; }
.st-key-barra_filtros_servicios > div button * {
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}
/* Navegación principal: cápsulas compactas por módulo. */
.st-key-barra_modulos_principales > div button {
    width:auto !important;
    min-width:0 !important;
    max-width:190px !important;
    border-radius:999px !important;
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
    border-width:2px !important;
}
.st-key-barra_modulos_principales > div:nth-child(1) button { background:#176a78 !important; border-color:#4bd0dc !important; }
.st-key-barra_modulos_principales > div:nth-child(2) button { background:#24568c !important; border-color:#72a9ff !important; }
.st-key-barra_modulos_principales > div:nth-child(3) button { background:#765518 !important; border-color:#efbb5c !important; }
.st-key-barra_modulos_principales > div:nth-child(4) button { background:#79421b !important; border-color:#ffb27d !important; }
.st-key-barra_modulos_principales > div:nth-child(5) button { background:#176b4f !important; border-color:#72e0b7 !important; }
.st-key-barra_modulos_principales > div:nth-child(6) button { background:#124d3c !important; border-color:#1cab7a !important; }
.st-key-barra_modulos_principales > div:nth-child(7) button { background:#3a4a61 !important; border-color:#94a3b8 !important; }
.st-key-barra_modulos_principales > div button * {
    color:#ffffff !important;
    -webkit-text-fill-color:#ffffff !important;
    font-weight:900 !important;
}

/* Botones: colores equivalentes a la versión de escritorio */
div.stButton > button,
.stDownloadButton > button,
button[kind="secondary"],
button[kind="primary"] {
    border-radius: 10px !important;
    min-height: 36px !important;
    font-family: "Segoe UI", Arial, sans-serif !important;
    font-weight: 700 !important;
    transition: transform .16s ease, filter .16s ease, box-shadow .16s ease;
}
div.stButton > button,
.stDownloadButton > button,
button[kind="secondary"] {
    background: #22344a !important;
    color: var(--dc-text) !important;
    border: 1px solid #344a63 !important;
    box-shadow: none !important;
}
div.stButton > button:hover,
.stDownloadButton > button:hover,
button[kind="secondary"]:hover,
button[kind="primary"]:hover {
    filter: brightness(1.08);
    transform: translateY(-1px);
}
div.stButton > button[kind="primary"],
button[kind="primary"] {
    background: linear-gradient(135deg, var(--dc-green), var(--dc-green-dark)) !important;
    color: #fff !important;
    border: 0 !important;
    box-shadow: 0 5px 15px rgba(18,134,95,.18) !important;
    min-height: 42px !important;
}

/* Prioridad final del botón Guardar Orden sobre las reglas generales. */
div[class*="st-key-t_btn_save_"] button[kind="secondary"],
div[class*="st-key-t_btn_save_"] button[data-testid^="stBaseButton"] {
    background: linear-gradient(135deg, #7c3aed, #4338ca) !important;
    border: 2px solid #c4b5fd !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    font-weight: 900 !important;
    box-shadow: 0 0 0 2px rgba(196,181,253,.14), 0 7px 18px rgba(124,58,237,.34) !important;
}
div[class*="st-key-t_btn_save_"] button[kind="secondary"]:hover,
div[class*="st-key-t_btn_save_"] button[data-testid^="stBaseButton"]:hover {
    background: linear-gradient(135deg, #8b5cf6, #4f46e5) !important;
    box-shadow: 0 0 0 3px rgba(196,181,253,.18), 0 9px 22px rgba(124,58,237,.44) !important;
}

/* Campos de entrada y selectores */
div[data-testid="stTextInput"] label,
div[data-testid="stTextArea"] label,
div[data-testid="stNumberInput"] label,
div[data-testid="stSelectbox"] label,
div[data-testid="stFileUploader"] label,
div[data-testid="stDateInput"] label {
    color: #b7c7d8 !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea,
div[data-testid="stNumberInput"] input,
div[data-testid="stSelectbox"] [role="combobox"],
div[data-testid="stDateInput"] input {
    background: var(--dc-panel-3) !important;
    color: var(--dc-text) !important;
    -webkit-text-fill-color: var(--dc-text) !important;
    border: 1px solid #30445e !important;
    border-radius: 10px !important;
}
div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus,
div[data-testid="stNumberInput"] input:focus,
div[data-testid="stSelectbox"] [role="combobox"]:focus {
    border-color: var(--dc-cyan) !important;
    box-shadow: 0 0 0 3px rgba(75,208,220,.12) !important;
}
div[data-testid="stTextInput"] input::placeholder,
div[data-testid="stTextArea"] textarea::placeholder {
    color: #9aadc2 !important;
    opacity: 1 !important;
}

/* Evidencias de ingreso: cápsula visual acorde con el nuevo formulario. */
div[class*="st-key-fotos_ingreso_"] {
    padding: 12px 14px 14px !important;
    margin: 12px 0 14px !important;
    border: 2px solid #f59e0b !important;
    border-radius: 15px !important;
    background: linear-gradient(145deg, #713315, #3c1d0e) !important;
    box-shadow: 0 0 0 2px rgba(245,158,11,.14), 0 8px 20px rgba(0,0,0,.22) !important;
}
div[class*="st-key-fotos_ingreso_"] label {
    color: #fde68a !important;
    font-weight: 900 !important;
    letter-spacing: .01em !important;
}
div[class*="st-key-fotos_ingreso_"] [data-testid="stFileUploaderDropzone"] {
    background: rgba(8,19,33,.72) !important;
    border: 1px dashed #fbbf24 !important;
    border-radius: 11px !important;
    padding: 10px !important;
}
div[class*="st-key-fotos_ingreso_"] [data-testid="stFileUploaderDropzone"] small,
div[class*="st-key-fotos_ingreso_"] [data-testid="stFileUploaderDropzone"] span {
    color: #fef3c7 !important;
}
div[class*="st-key-fotos_ingreso_"] [data-testid="stFileUploaderDropzone"] button {
    background: linear-gradient(135deg, #f59e0b, #c2410c) !important;
    border: 1px solid #fde68a !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-weight: 900 !important;
}

/* Tablas y datos */
div[data-testid="stDataFrame"],
div[data-testid="stTable"] {
    border: 1px solid var(--dc-line) !important;
    border-radius: 12px !important;
    overflow: hidden;
}
[data-testid="stDataFrame"] th,
[data-testid="stTable"] th {
    background: var(--dc-panel-2) !important;
    color: var(--dc-cyan) !important;
}

/* Alertas, avisos y separadores */
div[data-testid="stAlert"] {
    border-radius: 10px !important;
    border-left-width: 3px !important;
}
hr {
    border-color: rgba(42,60,84,.75) !important;
}

/* Barra inferior existente */
.status-bar {
    background: #0c192a !important;
    color: #72e0b7 !important;
    border-top: 1px solid var(--dc-line) !important;
    box-shadow: 0 -8px 22px rgba(0,0,0,.14);
}

/* Diálogos de Streamlit */
div[data-testid="stDialog"] > div {
    background: linear-gradient(145deg, #14233a, #0f1c2e) !important;
    border: 1px solid #344b66 !important;
    border-radius: 18px !important;
    box-shadow: 0 24px 70px rgba(0,0,0,.42) !important;
}

/* Logo y elementos multimedia sin alterar su contenido */
[data-testid="stImage"] img {
    border-radius: 10px;
}

/* Campo destacado del Banco de Reparación: conserva su lógica y datos, pero
   resalta la secuencia de desbloqueo con un color propio. */
div[class*="st-key-edit_pat_"] {
    padding: 10px 12px 12px !important;
    border: 2px solid #f59e0b !important;
    border-radius: 12px !important;
    background: linear-gradient(145deg, #3b2508, #241707) !important;
    box-shadow: 0 0 0 2px rgba(245,158,11,.16), 0 8px 20px rgba(0,0,0,.20) !important;
}
div[class*="st-key-edit_pat_"] label,
div[class*="st-key-edit_pat_"] label p,
div[class*="st-key-edit_pat_"] label span {
    color: #ffd166 !important;
    -webkit-text-fill-color: #ffd166 !important;
    font-size: 1.05rem !important;
    font-weight: 900 !important;
}
div[class*="st-key-edit_pat_"] input {
    background: #fffaf0 !important;
    color: #241707 !important;
    -webkit-text-fill-color: #241707 !important;
    caret-color: #241707 !important;
    border: 2px solid #f59e0b !important;
    font-size: 1.08rem !important;
    font-weight: 800 !important;
    box-shadow: 0 0 0 2px rgba(245,158,11,.12) !important;
}
div[class*="st-key-edit_pat_"] input:focus {
    border-color: #fde68a !important;
    box-shadow: 0 0 0 3px rgba(253,230,138,.35) !important;
}
div[class*="st-key-t_pat_"] {
    margin-top: 8px !important;
    padding: 8px 10px 10px !important;
    border: 2px solid #a78bfa !important;
    border-radius: 12px !important;
    background: linear-gradient(145deg, #312e81, #1e1b4b) !important;
    box-shadow: 0 0 0 2px rgba(167,139,250,.15), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-t_pat_"] label,
div[class*="st-key-t_pat_"] label p,
div[class*="st-key-t_pat_"] label span {
    color: #ddd6fe !important;
    -webkit-text-fill-color: #ddd6fe !important;
    font-weight: 900 !important;
}
div[class*="st-key-t_pat_"] input {
    background: #faf5ff !important;
    color: #1e1b4b !important;
    -webkit-text-fill-color: #1e1b4b !important;
    caret-color: #1e1b4b !important;
    border: 2px solid #a78bfa !important;
    font-weight: 800 !important;
}
div[class*="st-key-pin_contrasena_edit_"] {
    margin: 8px 0 !important;
    padding: 8px 10px 10px !important;
    border: 2px solid #c084fc !important;
    border-radius: 12px !important;
    background: linear-gradient(145deg, #4c1d95, #2e1065) !important;
    box-shadow: 0 0 0 2px rgba(192,132,252,.14), 0 6px 16px rgba(0,0,0,.18) !important;
}
div[class*="st-key-pin_contrasena_edit_"] label,
div[class*="st-key-pin_contrasena_edit_"] label p,
div[class*="st-key-pin_contrasena_edit_"] label span {
    color: #f3e8ff !important;
    -webkit-text-fill-color: #f3e8ff !important;
    font-weight: 900 !important;
}
div[class*="st-key-pin_contrasena_edit_"] input {
    background: #faf5ff !important;
    color: #2e1065 !important;
    -webkit-text-fill-color: #2e1065 !important;
    caret-color: #2e1065 !important;
    border: 2px solid #c084fc !important;
    font-weight: 800 !important;
}

/* Acciones de evidencias: dos cápsulas independientes y fáciles de identificar. */
div[class*="st-key-ver_evidencias_"] button {
    background: linear-gradient(135deg, #075985, #0284c7) !important;
    color: #e0f2fe !important;
    border: 2px solid #38bdf8 !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
    box-shadow: 0 4px 12px rgba(14,165,233,.28) !important;
}
div[class*="st-key-cargar_evidencias_"] button {
    background: linear-gradient(135deg, #9a3412, #ea580c) !important;
    color: #fff7ed !important;
    border: 2px solid #fb923c !important;
    border-radius: 999px !important;
    font-weight: 900 !important;
    box-shadow: 0 4px 12px rgba(249,115,22,.28) !important;
}
div[class*="st-key-ver_evidencias_"] button:hover,
div[class*="st-key-cargar_evidencias_"] button:hover {
    filter: brightness(1.12) !important;
    transform: translateY(-1px);
}
div[class*="st-key-devolver_material_"] button {
    background: linear-gradient(135deg, #7f1d1d, #dc2626) !important;
    color: #fee2e2 !important;
    border: 2px solid #f87171 !important;
    border-radius: 999px !important;
    font-family: "Arial Black", Arial, sans-serif !important;
    font-weight: 900 !important;
    letter-spacing: .02em !important;
    box-shadow: 0 4px 12px rgba(239,68,68,.28) !important;
}
div[class*="st-key-agregar_material_ficha_"] button {
    background: linear-gradient(135deg, #065f46, #059669) !important;
    color: #d1fae5 !important;
    border: 2px solid #34d399 !important;
    border-radius: 999px !important;
    font-family: "Trebuchet MS", Arial, sans-serif !important;
    font-weight: 900 !important;
    letter-spacing: .02em !important;
    box-shadow: 0 4px 12px rgba(16,185,129,.28) !important;
}
div[class*="st-key-devolver_material_"] button:hover,
div[class*="st-key-agregar_material_ficha_"] button:hover {
    filter: brightness(1.12) !important;
    transform: translateY(-1px);
}
/* Módulo de puntos: Redimir puntos es un control funcional y compacto. */
div[class*="st-key-redimir_puntos_"] [data-testid="stExpander"] {
    border: 2px solid #facc15 !important;
    border-radius: 999px !important;
    background: linear-gradient(135deg, #854d0e, #ca8a04) !important;
    box-shadow: 0 4px 12px rgba(234,179,8,.25) !important;
    overflow: hidden !important;
}
div[class*="st-key-redimir_puntos_"] [data-testid="stExpander"] summary {
    color: #fff7c2 !important;
    font-family: "Arial Black", Arial, sans-serif !important;
    font-weight: 900 !important;
    letter-spacing: .03em !important;
}
div[class*="st-key-redimir_puntos_"] [data-testid="stExpander"] summary p,
div[class*="st-key-redimir_puntos_"] [data-testid="stExpander"] summary span {
    color: #fff7c2 !important;
    -webkit-text-fill-color: #fff7c2 !important;
    font-weight: 900 !important;
}
div[class*="st-key-redimir_puntos_"] [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
    background: #3b2508 !important;
    border-top: 1px solid rgba(250,204,21,.45) !important;
    padding: 10px 14px !important;
}
div[class*="st-key-confirmar_redencion_"] button {
    width: auto !important;
    min-width: 170px !important;
    padding: 6px 16px !important;
    border-radius: 999px !important;
    background: linear-gradient(135deg, #854d0e, #d97706) !important;
    color: #fff7ed !important;
    border: 2px solid #fbbf24 !important;
    font-family: "Trebuchet MS", Arial, sans-serif !important;
    font-weight: 900 !important;
    box-shadow: 0 4px 12px rgba(245,158,11,.25) !important;
}
div[class*="st-key-ver_movimientos_puntos_unificado_"] button {
    width: auto !important;
    min-width: 150px !important;
    padding: 6px 15px !important;
    border-radius: 999px !important;
    background: linear-gradient(135deg, #3730a3, #6366f1) !important;
    color: #eef2ff !important;
    border: 2px solid #a5b4fc !important;
    font-family: "Segoe UI", Arial, sans-serif !important;
    font-weight: 900 !important;
    box-shadow: 0 4px 12px rgba(99,102,241,.28) !important;
}
div[class*="st-key-confirmar_redencion_"] button:hover,
div[class*="st-key-ver_movimientos_puntos_unificado_"] button:hover {
    filter: brightness(1.12) !important;
    transform: translateY(-1px);
}

/* Adaptación para pantallas pequeñas */
@media (max-width: 850px) {
    .main .block-container { padding: 1rem .75rem 3.5rem; }
    .stTabs [data-baseweb="tab"] { padding: 0 10px !important; font-size: 13px !important; }
    .jd-card { padding: 13px !important; }
}
@media (max-width: 480px) {
    .stTabs [data-baseweb="tab-list"] { overflow-x: auto !important; }
    .stTabs [data-baseweb="tab"] { white-space: nowrap !important; min-width: max-content !important; }
    .main .block-container { padding-left: .55rem; padding-right: .55rem; }
}
</style>
""", unsafe_allow_html=True)

def asegurar_tokens_seguimiento(df_ordenes):
    """Completa tokens faltantes en lote y actualiza el DataFrame."""
    if df_ordenes is None or df_ordenes.empty or "SeguimientoToken" not in df_ordenes.columns:
        return df_ordenes
    faltantes = []
    for _, fila in df_ordenes.iterrows():
        token = str(fila.get("SeguimientoToken") or "").strip()
        if not token:
            faltantes.append((int(fila["ID"]), secrets.token_urlsafe(24)))
    if faltantes:
        conn_tokens = obtener_conexion()
        cur_tokens = conn_tokens.cursor()
        for orden_id, token in faltantes:
            cur_tokens.execute(
                "UPDATE ordenes_servicio SET seguimiento_token = ? WHERE id = ? AND (seguimiento_token IS NULL OR seguimiento_token = '')",
                (token, orden_id),
            )
        conn_tokens.commit()
        conn_tokens.close()
        for orden_id, token in faltantes:
            df_ordenes.loc[df_ordenes["ID"] == orden_id, "SeguimientoToken"] = token
    return df_ordenes


def construir_enlace_reenvio_seguimiento(orden_id, cliente, telefono, equipo, cedula, estado, token):
    """Construye WhatsApp usando los datos ya cargados, sin consultar Turso por cada fila."""
    if str(estado or "").strip().upper() in ("ENTREGADO", "SIN SOLUCIÓN - ENTREGADO"):

        return "<span style='color:#94a3b8;font-size:11px;'>Seguimiento cerrado</span>"
    numero = re.sub(r"\D", "", str(telefono or ""))
    if not numero:
        return "<span style='color:#f6c85f;font-size:11px;'>Sin teléfono</span>"
    token = str(token or "").strip()
    if not token:
        return "<span style='color:#f6c85f;font-size:11px;'>Sin enlace</span>"
    try:
        encabezados = dict(st.context.headers)
    except Exception:
        encabezados = {}
    host = encabezados.get("X-Forwarded-Host") or encabezados.get("Host") or "datacontroljd.streamlit.app"
    host = str(host).split(",")[0].strip()
    url_seguimiento = f"https://{host}/?seguimiento={quote(token)}"
    acceso = "los últimos 4 dígitos de su cédula" if str(cedula or "").strip() else "su nombre completo o los últimos 4 dígitos del teléfono registrado"
    mensaje = (
        f"Apreciado(a) {cliente or 'cliente'}, aquí puede consultar el estado de su equipo "
        f"{equipo or ''}:\n\n{url_seguimiento}\n\n"
        f"Número de orden: {int(orden_id):04d}\n"
        f"Para ingresar, use {acceso}.\n\nGracias por confiar en nosotros."
    )
    url_whatsapp = f"https://api.whatsapp.com/send?phone=57{numero}&text={quote(mensaje)}"
    return (
        f"<a href='{escape(url_whatsapp, quote=True)}' target='_blank' rel='noopener' "
        "style='background:#25d366;color:#062b1b;padding:7px 9px;border-radius:7px;"
        "text-decoration:none;font-weight:800;font-size:10px;display:inline-block;white-space:nowrap;'>"
        "💬 Reenviar seguimiento</a>"
    )


# Paleta visual fija para que cada estado se reconozca rápidamente.
COLORES_ESTADOS = {
    "PENDIENTE": ("#efbb5c", "#3d2d0f", "#ffd98a"),
    "EN REVISIÓN": ("#347ff0", "#102b59", "#a9c9ff"),
    "ESPERANDO REPUESTO": ("#f97316", "#4a2110", "#ffb27d"),
    "EN PROCESO": ("#8b5cf6", "#2e1b5d", "#d8c4ff"),
    "REPARADO": ("#4bd0dc", "#103a40", "#9bf3f7"),
    "ENTREGADO": ("#1cab7a", "#103d31", "#8be8c5"),
    "GARANTÍA": ("#a78bfa", "#30205e", "#d8c9ff"),
    "SIN SOLUCIÓN": ("#ed6573", "#4b1821", "#ffb0b8"),
    "SIN SOLUCIÓN - ENTREGADO": ("#f59e0b", "#4a2a05", "#fde68a"),
}


def etiqueta_estado_html(estado, prefijo=""):
    """Devuelve una etiqueta coloreada sin modificar el valor real del estado."""
    estado_limpio = str(estado or "PENDIENTE").strip().upper()
    color, fondo, texto = COLORES_ESTADOS.get(
        estado_limpio, ("#94a3b8", "#263244", "#e2e8f0")
    )
    return (
        f'<span style="display:inline-block;background:{fondo};color:{texto};'
        f'border:1px solid {color};border-left:4px solid {color};border-radius:999px;'
        f'padding:5px 10px;font-weight:850;font-size:12px;letter-spacing:.01em;white-space:nowrap;">'
        f'{escape(prefijo)}{escape(estado_limpio)}</span>'
    )


def formatear_estado_selector(estado):
    """Muestra un indicador visual en el selectbox y conserva el valor original."""
    simbolos = {
        "PENDIENTE": "🟠",
        "EN REVISIÓN": "🔵",
        "ESPERANDO REPUESTO": "🟧",
        "EN PROCESO": "🟣",
        "REPARADO": "🟦",
        "ENTREGADO": "🟢",
        "GARANTÍA": "🟪",
        "SIN SOLUCIÓN": "🔴",
        "SIN SOLUCIÓN - ENTREGADO": "🟠",
    }
    estado_limpio = str(estado or "").strip().upper()
    return f"{simbolos.get(estado_limpio, '⚪')} {estado_limpio}"

# --- ENLACE PÚBLICO DE SEGUIMIENTO ---
try:
    token_seguimiento_publico = str(st.query_params.get("seguimiento", "") or "").strip()
except Exception:
    token_seguimiento_publico = ""
es_seguimiento_publico = bool(token_seguimiento_publico)

# --- SISTEMA DE AUTENTICACIÓN Y SESIÓN PERSISTENTE ---
if 'autenticado' not in st.session_state:
    st.session_state.autenticado = False
if not st.session_state.autenticado and not es_seguimiento_publico:
    logo_login_b64 = ""
    logo_login_mime = "image/png"
    try:
        conn_login_logo = obtener_conexion()
        cur_login_logo = conn_login_logo.cursor()
        cur_login_logo.execute("SELECT logo_path FROM configuracion WHERE id = 1")
        fila_login_logo = cur_login_logo.fetchone()
        conn_login_logo.close()
        ruta_login_logo = str(fila_login_logo[0] or "") if fila_login_logo else ""
        if ruta_login_logo and os.path.exists(ruta_login_logo):
            with open(ruta_login_logo, "rb") as archivo_login_logo:
                logo_login_b64 = base64.b64encode(archivo_login_logo.read()).decode("ascii")
            extension_logo = Path(ruta_login_logo).suffix.lower()
            logo_login_mime = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".gif": "image/gif",
                ".svg": "image/svg+xml",
            }.get(extension_logo, "image/png")
    except Exception:
        logo_login_b64 = ""
    logo_login_html = (
        f'<img src="data:{logo_login_mime};base64,{logo_login_b64}" alt="Logo del negocio">'
        if logo_login_b64 else "🔐"
    )
    col_l1, col_l2, col_l3 = st.columns([1, 1.5, 1])
    with col_l2:
        st.markdown(
            f"""
            <div class="login-brand">
                <div class="login-brand-mark">{logo_login_html}</div>
                <div class="login-brand-title">DATACONTROL JD</div>
                <p class="login-brand-subtitle">Acceso seguro al sistema de gestión</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.form(key="form_login"):
            usuario_ingresado = st.text_input("Usuario", value="JADITHCELL")
            password_ingresado = st.text_input("Contraseña", type="password", value="19892026")
            btn_ingresar = st.form_submit_button("🔓  Ingresar al Sistema", type="primary", use_container_width=True)
            
            if btn_ingresar:
                if usuario_ingresado == "JADITHCELL" and password_ingresado == "19892026":
                    st.session_state.autenticado = True
                    st.rerun()
                else:
                    st.error("Usuario o contraseña incorrectos.")
        st.markdown(
            '<div class="login-footnote">CREADO POR JADITHCELL COMUNICACIONES</div>',
            unsafe_allow_html=True,
        )
    st.stop()
elif st.session_state.autenticado:
    with st.sidebar:
        st.markdown("### ⚙️ Control de Sesión")
        if st.button("🚪 Cerrar Sesión", key="cerrar_sesion_sidebar"):
            st.session_state.autenticado = False
            st.rerun()

# --- INICIALIZACIÓN Y MIGRACIÓN SEGURA DE BD ---
# Streamlit vuelve a ejecutar el archivo después de muchas interacciones.
# Cachear solo esta operación evita repetir migraciones e índices en cada rerun;
# no cachea datos ni modifica la lógica de ventas, órdenes o inventario.
@st.cache_resource(show_spinner=False)
def inicializar_bd():
    conn = obtener_conexion()
    cursor = conn.cursor()
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS productos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT, 
                        codigo TEXT,
                        nombre TEXT, 
                        precio_compra REAL, 
                        precio_venta REAL, 
                        stock INTEGER,
                        proveedor TEXT,
                        categoria TEXT)''')
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS ordenes_servicio (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        cliente TEXT,
                        cedula TEXT,
                        telefono TEXT,
                        direccion TEXT,
                        equipo TEXT,
                        imei TEXT,
                        falla TEXT,
                        costo REAL,
                        abono REAL,
                        estado TEXT,
                        pin_patron TEXT,
                        detalles_chequeo TEXT,
                        foto_path TEXT,
                        fecha TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS evidencias_orden (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        orden_id INTEGER NOT NULL,
                        nombre_archivo TEXT NOT NULL,
                        contenido BLOB NOT NULL,
                        tipo_mime TEXT DEFAULT 'image/jpeg',
                        fecha TEXT,
                        FOREIGN KEY (orden_id) REFERENCES ordenes_servicio(id))''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS ventas (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        codigo TEXT,
                        nombre TEXT,
                        cantidad INTEGER,
                        total REAL,
                        imei1 TEXT,
                        imei2 TEXT,
                        prestamo INTEGER DEFAULT 0,
                        notas TEXT,
                        fecha TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS creditos_venta (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        venta_ref TEXT UNIQUE NOT NULL,
                        cliente TEXT,
                        cedula TEXT,
                        telefono TEXT,
                        total REAL DEFAULT 0,
                        abonado REAL DEFAULT 0,
                        saldo REAL DEFAULT 0,
                        estado TEXT DEFAULT 'PENDIENTE',
                        fecha TEXT,
                        actualizado TEXT,
                        fecha_vencimiento TEXT,
                        notas TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS abonos_credito (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        credito_id INTEGER NOT NULL,
                        venta_ref TEXT NOT NULL,
                        cliente TEXT,
                        cedula TEXT,
                        monto REAL NOT NULL,
                        fecha TEXT,
                        detalle TEXT,
                        UNIQUE(venta_ref, fecha, monto),
                        FOREIGN KEY (credito_id) REFERENCES creditos_venta(id))''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS clientes_puntos (
                        cedula TEXT PRIMARY KEY,
                        cliente TEXT,
                        telefono TEXT,
                        puntos_disponibles INTEGER DEFAULT 0,
                        actualizado TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS movimientos_puntos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        cedula TEXT NOT NULL,
                        cliente TEXT,
                        puntos INTEGER NOT NULL,
                        tipo_movimiento TEXT NOT NULL,
                        referencia TEXT NOT NULL,
                        valor_pagado REAL DEFAULT 0,
                        detalle TEXT,
                        fecha TEXT,
                        UNIQUE(cedula, tipo_movimiento, referencia))''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS configuracion (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        nombre_empresa TEXT,
                        propietario TEXT,
                        nit TEXT,
                        direccion TEXT,
                        telefono TEXT,
                        garantia_dias TEXT,
                        garantia_taller TEXT,
                        logo_path TEXT,
                        modo_taller INTEGER)''')

    cursor.execute("SELECT COUNT(*) FROM configuracion")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO configuracion (nombre_empresa, propietario, nit, direccion, telefono, garantia_dias, garantia_taller, logo_path, modo_taller) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        ("JADITHCELL COMUNICACIONES", "GADIEL NOVOA GUTIERREZ", "N/A", "Los Andes, Magdalena", "321 676 5590", "30 días de garantía en accesorios", "30 días de garantía en reparaciones (No cubre humedad o golpes)", "", 1))
    
    for col_sql in [
        "ALTER TABLE configuracion ADD COLUMN modo_taller INTEGER DEFAULT 1",
        "ALTER TABLE ventas ADD COLUMN prestamo INTEGER DEFAULT 0",
        "ALTER TABLE ventas ADD COLUMN imei1 TEXT",
        "ALTER TABLE ventas ADD COLUMN imei2 TEXT",
        "ALTER TABLE ventas ADD COLUMN notas TEXT",
        "ALTER TABLE ventas ADD COLUMN cliente TEXT",
        "ALTER TABLE ventas ADD COLUMN cedula TEXT",
        "ALTER TABLE ventas ADD COLUMN telefono TEXT",
        "ALTER TABLE ventas ADD COLUMN venta_ref TEXT",
        "ALTER TABLE ventas ADD COLUMN recibido REAL DEFAULT 0",
        "ALTER TABLE ventas ADD COLUMN vuelto REAL DEFAULT 0",
        "ALTER TABLE ventas ADD COLUMN orden_id INTEGER",
        "ALTER TABLE ventas ADD COLUMN tipo_venta TEXT DEFAULT 'VENTA DIRECTA'",
        "ALTER TABLE creditos_venta ADD COLUMN fecha_vencimiento TEXT",
        "ALTER TABLE ordenes_servicio ADD COLUMN firma_path TEXT",
        "ALTER TABLE ordenes_servicio ADD COLUMN seguimiento_token TEXT"
    ]:
        try:
            cursor.execute(col_sql)
            conn.commit()
        except:
            pass

    # Índices no destructivos: aceleran búsquedas y filtros sin cambiar ningún dato.
    indices_sql = [
        "CREATE INDEX IF NOT EXISTS idx_ordenes_estado_fecha ON ordenes_servicio(estado, fecha)",
        "CREATE INDEX IF NOT EXISTS idx_ordenes_seguimiento_token ON ordenes_servicio(seguimiento_token)",
        "CREATE INDEX IF NOT EXISTS idx_ordenes_cedula ON ordenes_servicio(cedula)",
        "CREATE INDEX IF NOT EXISTS idx_ordenes_cliente ON ordenes_servicio(cliente)",
        "CREATE INDEX IF NOT EXISTS idx_productos_codigo ON productos(codigo)",
        "CREATE INDEX IF NOT EXISTS idx_productos_nombre ON productos(nombre)",
        "CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha)",
        "CREATE INDEX IF NOT EXISTS idx_ventas_orden_tipo ON ventas(orden_id, tipo_venta)",
        "CREATE INDEX IF NOT EXISTS idx_evidencias_orden ON evidencias_orden(orden_id)",
        "CREATE INDEX IF NOT EXISTS idx_movimientos_puntos_cedula ON movimientos_puntos(cedula)",
        "CREATE INDEX IF NOT EXISTS idx_creditos_estado_fecha ON creditos_venta(estado, fecha)",
        "CREATE INDEX IF NOT EXISTS idx_creditos_cliente ON creditos_venta(cliente, cedula)",
        "CREATE INDEX IF NOT EXISTS idx_abonos_credito ON abonos_credito(credito_id, fecha)",
    ]
    for indice_sql in indices_sql:
        try:
            cursor.execute(indice_sql)
        except Exception:
            # Un índice que ya exista o una base antigua no debe impedir el arranque.
            pass

    conn.commit()
    conn.close()

inicializar_bd()

if es_seguimiento_publico:
    mostrar_seguimiento_publico(token_seguimiento_publico)
    st.stop()

def obtener_datos_config():
    try:
        conn = obtener_conexion()
        cursor = conn.cursor()
        cursor.execute("SELECT nombre_empresa, propietario, nit, direccion, telefono, garantia_dias, garantia_taller, logo_path, modo_taller FROM configuracion WHERE id = 1")
        row = cursor.fetchone()
        conn.close()
        if row:
            return {
                "empresa": row[0] or "JADITHCELL COMUNICACIONES",
                "propietario": row[1] or "GADIEL NOVOA GUTIERREZ",
                "nit": row[2] or "N/A",
                "direccion": row[3] or "Los Andes, Magdalena",
                "telefono": row[4] or "321 676 5590",
                "garantia": row[5] or "30 días de garantía en accesorios",
                "garantia_taller": row[6] or "30 días de garantía en reparaciones",
                "logo_path": row[7] or "",
                "modo_taller": int(row[8]) if row[8] is not None else 1
            }
    except: pass
    return {
        "empresa": "JADITHCELL COMUNICACIONES",
        "propietario": "GADIEL NOVOA GUTIERREZ",
        "nit": "N/A",
        "direccion": "Los Andes, Magdalena",
        "telefono": "321 676 5590",
        "garantia": "30 días de garantía en accesorios",
        "garantia_taller": "30 días de garantía en reparaciones",
        "logo_path": "",
        "modo_taller": 1
    }

cfg = obtener_datos_config()

if 'carrito' not in st.session_state: st.session_state.carrito = []
if 'recibo_generado' not in st.session_state: st.session_state.recibo_generado = None
if 'recibo_taller' not in st.session_state: st.session_state.recibo_taller = None
if 'ficha_orden_id' not in st.session_state: st.session_state.ficha_orden_id = None
if 'patron_secuencia' not in st.session_state: st.session_state.patron_secuencia = ""
if 'patron_reset_token' not in st.session_state: st.session_state.patron_reset_token = 0
if 'firma_secuencia' not in st.session_state: st.session_state.firma_secuencia = ""
if 'form_counter' not in st.session_state: st.session_state.form_counter = 0
if 'venta_form_counter' not in st.session_state: st.session_state.venta_form_counter = 0
if 'confirmar_borrado_inv' not in st.session_state: st.session_state.confirmar_borrado_inv = False
if 'materiales_orden' not in st.session_state: st.session_state.materiales_orden = []

fc = st.session_state.form_counter

if 'val_ced' not in st.session_state: st.session_state.val_ced = ""
if 'val_nom' not in st.session_state: st.session_state.val_nom = ""
if 'val_tel' not in st.session_state: st.session_state.val_tel = ""
if 'val_dir' not in st.session_state: st.session_state.val_dir = ""

enc_col1, enc_col2 = st.columns([5, 1])
with enc_col1:
    st.markdown(f"### ⚙️ DATACONTROL JD v{VERSION_ACTUAL} - {cfg['empresa']}")
with enc_col2:
    if st.button(
        "🔄 Actualizar todo",
        use_container_width=True,
        key="btn_actualizar_todo_global",
        help="Vuelve a consultar inventario, ventas, órdenes y configuración en Turso",
    ):
        st.rerun(scope="app")

if "modulo_principal_activo" not in st.session_state:
    st.session_state.modulo_principal_activo = "ventas"

modulos_principales = [
    ("ventas", "🛒  VENTAS", "Módulo de ventas"),
    ("historial", "📊  HISTORIAL", "Historial de ventas"),
    ("puntos", "⭐  PUNTOS", "Programa de puntos"),
    ("inventario", "📦  INVENTARIO", "Control de inventario"),
]
if cfg['modo_taller'] == 1:
    modulos_principales.extend([
        ("crear_orden", "➕  CREAR ORDEN", "Crear orden de servicio"),
        ("servicios", "🛠️  SERVICIOS", "Banco de reparación"),
    ])
modulos_principales.append(("configuracion", "⚙️  CONFIGURACIÓN", "Configuración del negocio"))

with st.container(key="barra_modulos_principales", horizontal=True, horizontal_alignment="left", gap="small"):
    for modulo_id, modulo_label, modulo_help in modulos_principales:
        if st.button(
            modulo_label,
            key=f"nav_modulo_{modulo_id}",
            help=modulo_help,
            type="secondary",
        ):
            st.session_state.modulo_principal_activo = modulo_id
            st.rerun(scope="app")

# =========================================================
# 🛒 MÓDULO DE VENTAS
# =========================================================
if st.session_state.modulo_principal_activo == "ventas":
    if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
        col_lg1, col_lg2, col_lg3 = st.columns([2, 1, 2])
        with col_lg2:
            st.image(cfg['logo_path'], width=120)

    st.markdown('<div class="jd-card">', unsafe_allow_html=True)
    c_col1, c_col2, c_col3 = st.columns(3)
    with c_col1:
        st.markdown('<div class="lbl-amarillo">Identificación Cliente</div>', unsafe_allow_html=True)
        v_cedula = st.text_input("Cédula", placeholder="Cédula o NIT...", label_visibility="collapsed", key=f"v_ced_{st.session_state.venta_form_counter}")
    with c_col2:
        st.markdown('<div class="lbl-amarillo">Nombre Cliente</div>', unsafe_allow_html=True)
        v_nombre_cliente = st.text_input("Nombre", placeholder="Nombre completo...", label_visibility="collapsed", key=f"v_nom_{st.session_state.venta_form_counter}")
    with c_col3:
        st.markdown('<div class="lbl-amarillo">Teléfono Cliente</div>', unsafe_allow_html=True)
        v_telefono = st.text_input("Teléfono", placeholder="Número de contacto...", label_visibility="collapsed", key=f"v_tel_{st.session_state.venta_form_counter}")
    st.markdown('</div>', unsafe_allow_html=True)

    col_izq, col_der = st.columns([2.8, 1.2])

    with col_izq:
        st.markdown('<div class="jd-card">', unsafe_allow_html=True)
        
        conn = obtener_conexion()
        cursor = conn.cursor()
        cursor.execute("SELECT id, codigo, nombre, precio_venta, stock FROM productos WHERE stock > 0 ORDER BY categoria ASC, nombre ASC")
        lista_prods = cursor.fetchall()
        conn.close()

        dict_por_codigo = {str(p[1]): p for p in lista_prods if p[1]}
        dict_por_nombre = {f"{p[2]} (Stock: {p[4]} | ${p[3]:,.0f})": p for p in lista_prods}

        with st.form(key="form_agregar_carrito", clear_on_submit=False):
            b_col1, b_col2, b_col3, b_col4 = st.columns([1.5, 2.5, 0.8, 0.8])
            with b_col1:
                cod_buscado = st.text_input("Búsqueda por Código", placeholder="Código...", key=f"v_cod_busc_{st.session_state.venta_form_counter}")
            with b_col2:
                prod_seleccionado_txt = st.selectbox("Búsqueda por nombre...", options=["-- Seleccione producto --"] + list(dict_por_nombre.keys()), key=f"v_sel_nom_{st.session_state.venta_form_counter}")
            with b_col3:
                v_cantidad = st.number_input("Cant", min_value=1, value=1, step=1, key=f"v_cant_num_{st.session_state.venta_form_counter}")
            with b_col4:
                st.markdown("<div style='padding-top: 24px;'>", unsafe_allow_html=True)
                btn_add = st.form_submit_button("➕ Agregar")
                st.markdown("</div>", unsafe_allow_html=True)

        producto_a_agregar = None
        if btn_add:
            if cod_buscado and cod_buscado in dict_por_codigo:
                producto_a_agregar = dict_por_codigo[cod_buscado]
            elif prod_seleccionado_txt != "-- Seleccione producto --":
                producto_a_agregar = dict_por_nombre[prod_seleccionado_txt]
            
            if producto_a_agregar:
                p_id, p_cod, p_nom, p_pre, p_stk = producto_a_agregar
                p_v_real = p_pre
                if v_cantidad > p_stk:
                    st.warning(f"Stock insuficiente para {p_nom}. Disponible: {p_stk}")
                else:
                    encontrado = False
                    for item in st.session_state.carrito:
                        if item['id'] == p_id:
                            if item['cantidad'] + v_cantidad > p_stk:
                                st.warning(f"Excede stock total disponible ({p_stk}).")
                                encontrado = True
                                break
                            item['cantidad'] += v_cantidad
                            item['total'] = item['cantidad'] * item['precio']
                            encontrado = True
                            break
                    if not encontrado:
                        st.session_state.carrito.append({
                            'id': p_id,
                            'codigo': p_cod or "N/A",
                            'nombre': p_nom,
                            'cantidad': v_cantidad,
                            'precio': p_v_real,
                            'total': p_v_real * v_cantidad
                        })
                    st.rerun()

        # --- VENTA PERSONALIZADA: artículos que no pertenecen al inventario ---
        st.markdown(
            """<div style="display:block;margin:10px 0 6px;padding:10px 15px;border-radius:999px;
            background:linear-gradient(135deg,#f97316,#c2410c);border:2px solid #fed7aa;
            color:#fff7ed;font-weight:950;letter-spacing:.02em;box-shadow:0 0 13px #f9731688;
            text-align:left;">📱 VENTA PERSONALIZADA · EQUIPO DE SEGUNDA / NO INVENTARIADO</div>""",
            unsafe_allow_html=True,
        )
        with st.expander("➕ Abrir / ocultar formulario de venta personalizada", expanded=False):
            st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
            st.caption("Registra celulares u otros artículos que no estén creados en el inventario. No descuenta stock.")
            st.markdown(
                """<style>
                div[data-testid="stExpander"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) {
                    background: linear-gradient(145deg, #1c2f46, #0d1b2d) !important;
                    border: 2px solid #f97316 !important;
                    border-radius: 18px !important;
                    box-shadow: 0 0 18px #f9731670 !important;
                }
                div[data-testid="stExpander"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) summary {
                    background: linear-gradient(135deg, #f97316, #c2410c) !important;
                    border-radius: 999px !important;
                    color: #fff7ed !important;
                    font-weight: 950 !important;
                }
                div[data-testid="stForm"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) {
                    background: linear-gradient(145deg, #172b40, #0e1d2f) !important;
                    border: 2px solid #f97316 !important;
                    border-radius: 18px !important;
                    padding: 14px !important;
                    box-shadow: 0 0 16px #f9731670 !important;
                }
                div[data-testid="stForm"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) label {
                    color: #fed7aa !important;
                    -webkit-text-fill-color: #fed7aa !important;
                    font-weight: 900 !important;
                }
                div[data-testid="stForm"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) input,
                div[data-testid="stForm"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) [data-baseweb="select"] > div {
                    background: #0b1726 !important;
                    border: 2px solid #fb923c !important;
                    border-radius: 12px !important;
                    color: #fff7ed !important;
                    -webkit-text-fill-color: #fff7ed !important;
                    box-shadow: 0 0 7px #f9731640 !important;
                }
                div[data-testid="stForm"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) input::placeholder {
                    color: #cbd5e1 !important;
                    -webkit-text-fill-color: #cbd5e1 !important;
                }
                div[data-testid="stForm"]:has(input[placeholder="Ejemplo: Samsung Galaxy A52"]) button {
                    background: linear-gradient(135deg, #f97316, #c2410c) !important;
                    border: 2px solid #fed7aa !important;
                    border-radius: 999px !important;
                    color: #fff !important;
                    font-weight: 950 !important;
                    box-shadow: 0 0 12px #f9731688 !important;
                }
                </style>""",
                unsafe_allow_html=True,
            )
            # El selector y su campo dependiente quedan fuera de st.form.
            # Así Streamlit vuelve a ejecutar inmediatamente al cambiar a
            # "Personalizado / escribir manualmente" y muestra el campo sin
            # obligar al usuario a pulsar primero el botón de agregar.
            fila_tipo = st.columns(2)
            with fila_tipo[0]:
                vp_tipo = st.selectbox(
                    "Tipo de artículo",
                    options=["Celular de segunda", "Tablet de segunda", "Computador de segunda", "Consola de segunda", "Otro artículo", "Personalizado / escribir manualmente"],
                    key=f"vp_tipo_{st.session_state.venta_form_counter}",
                )
            with fila_tipo[1]:
                vp_tipo_manual = st.text_input(
                    "Escriba el tipo de artículo" if vp_tipo == "Personalizado / escribir manualmente" else "Tipo personalizado (opcional)",
                    placeholder="Ejemplo: iPhone reacondicionado" if vp_tipo == "Personalizado / escribir manualmente" else "Seleccione tipo personalizado si lo necesita",
                    key=f"vp_tipo_manual_{st.session_state.venta_form_counter}",
                    disabled=vp_tipo != "Personalizado / escribir manualmente",
                )

            with st.form(key=f"form_venta_personalizada_{st.session_state.venta_form_counter}", clear_on_submit=False):
                vp_marca_modelo = st.text_input(
                    "Marca y modelo",
                    placeholder="Ejemplo: Samsung Galaxy A52",
                    key=f"vp_marca_modelo_{st.session_state.venta_form_counter}",
                )

                fila_imei = st.columns(2)
                with fila_imei[0]:
                    vp_imei1 = st.text_input(
                        "IMEI 1 / Serial (opcional)",
                        placeholder="Primer IMEI, serial o referencia",
                        key=f"vp_imei_{st.session_state.venta_form_counter}",
                    )
                with fila_imei[1]:
                    vp_imei2 = st.text_input(
                        "IMEI 2 (opcional)",
                        placeholder="Segundo IMEI, si el equipo tiene doble SIM",
                        key=f"vp_imei2_{st.session_state.venta_form_counter}",
                    )

                fila_cobro = st.columns(2)
                with fila_cobro[0]:
                    vp_precio = st.number_input(
                        "Precio unitario",
                        min_value=0.0,
                        value=0.0,
                        step=1000.0,
                        key=f"vp_precio_{st.session_state.venta_form_counter}",
                    )
                with fila_cobro[1]:
                    vp_cantidad = st.number_input(
                        "Cantidad",
                        min_value=1,
                        value=1,
                        step=1,
                        key=f"vp_cantidad_{st.session_state.venta_form_counter}",
                    )

                vp_detalle = st.text_area(
                    "Descripción adicional (opcional)",
                    placeholder="Ejemplo: 128 GB, color negro, incluye cargador",
                    height=72,
                    key=f"vp_detalle_{st.session_state.venta_form_counter}",
                )
                btn_add_personalizada = st.form_submit_button("➕ AGREGAR VENTA PERSONALIZADA")

            if btn_add_personalizada:
                tipo_personalizado = (vp_tipo_manual.strip() if vp_tipo == "Personalizado / escribir manualmente" else vp_tipo)
                nombre_personalizado = " ".join(
                    parte.strip() for parte in (tipo_personalizado, vp_marca_modelo) if str(parte or "").strip()
                )
                if vp_tipo == "Personalizado / escribir manualmente" and not vp_tipo_manual.strip():
                    st.warning("Escriba el tipo de artículo personalizado.")
                elif not vp_marca_modelo.strip():
                    st.warning("Escriba la marca y el modelo del artículo personalizado.")
                elif vp_precio <= 0:
                    st.warning("Ingrese un precio mayor que cero para la venta personalizada.")
                else:
                    st.session_state.carrito.append({
                        "id": None,
                        "codigo": "VENTA PERSONALIZADA",
                        "nombre": nombre_personalizado,
                        "cantidad": int(vp_cantidad),
                        "precio": float(vp_precio),
                        "total": float(vp_precio) * int(vp_cantidad),
                        "personalizado": True,
                        "tipo_personalizado": tipo_personalizado,
                        "descripcion_personalizada": vp_detalle.strip(),
                        "imei1": vp_imei1.strip(),
                        "imei2": vp_imei2.strip(),
                    })
                    st.success("Venta personalizada agregada al carrito.")
                    st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        
        # --- TABLA DE CARRITO CON PRECIO EDITABLE ---
        st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
        st.markdown('<div class="lbl-celeste">🛒 DETALLE DE VENTA (CARRITO) — (Puedes editar el precio unitario si hay descuento/incremento)</div>', unsafe_allow_html=True)
        
        if st.session_state.carrito:
            c_h1, c_h2, c_h3, c_h4, c_h5, c_h6, c_h7 = st.columns([0.6, 1.8, 2.8, 0.8, 1.8, 1.6, 1.4])
            with c_h1: st.markdown("<b style='font-size:11px; color:#94a3b8;'>#</b>", unsafe_allow_html=True)
            with c_h2: st.markdown("<b style='font-size:11px; color:#94a3b8;'>CÓDIGO</b>", unsafe_allow_html=True)
            with c_h3: st.markdown("<b style='font-size:11px; color:#94a3b8;'>PRODUCTO</b>", unsafe_allow_html=True)
            with c_h4: st.markdown("<b style='font-size:11px; color:#94a3b8;'>CANT</b>", unsafe_allow_html=True)
            with c_h5: st.markdown("<b style='font-size:11px; color:#94a3b8;'>PRECIO UNIT. ($)</b>", unsafe_allow_html=True)
            with c_h6: st.markdown("<b style='font-size:11px; color:#94a3b8;'>TOTAL</b>", unsafe_allow_html=True)
            with c_h7: st.markdown("<b style='font-size:11px; color:#94a3b8;'>ACCIONES</b>", unsafe_allow_html=True)

            st.markdown("<hr style='margin: 4px 0 8px 0; border-color: #1f293d;'>", unsafe_allow_html=True)

            for idx, item in enumerate(st.session_state.carrito):
                r_c1, r_c2, r_c3, r_c4, r_c5, r_c6, r_c7 = st.columns([0.6, 1.8, 2.8, 0.8, 1.8, 1.6, 1.4])
                with r_c1: st.markdown(f"<span style='font-size: 10px; color:#e2e8f0; padding-top:8px; display:inline-block;'>{idx+1}</span>", unsafe_allow_html=True)
                with r_c2: st.markdown(f"<span style='font-size: 10px; color:#38bdf8; padding-top:8px; display:inline-block;'>{item['codigo']}</span>", unsafe_allow_html=True)
                with r_c3: st.markdown(f"<span style='font-size: 10px; color:#ffffff; padding-top:8px; display:inline-block;'><b>{item['nombre']}</b></span>", unsafe_allow_html=True)
                with r_c4: st.markdown(f"<span style='font-size: 10px; color:#00ffcc; padding-top:8px; display:inline-block;'><b>{item['cantidad']}</b></span>", unsafe_allow_html=True)
                
                with r_c5:
                    nuevo_precio_input = st.number_input(
                        "Precio", 
                        min_value=0.0, 
                        value=float(item['precio']), 
                        step=500.0, 
                        key=f"edit_precio_{idx}",
                        label_visibility="collapsed"
                    )
                    if nuevo_precio_input != item['precio']:
                        item['precio'] = nuevo_precio_input
                        item['total'] = item['cantidad'] * nuevo_precio_input
                        st.rerun()

                with r_c6: st.markdown(f"<span style='font-size: 13px; color:#00ffcc; padding-top:8px; display:inline-block;'><b>${item['total']:,.0f}</b></span>", unsafe_allow_html=True)
                
                with r_c7:
                    sub_b1, sub_b2 = st.columns(2)
                    with sub_b1:
                        if st.button("➖", key=f"b_restar_{idx}", help="Restar 1 unidad"):
                            if item['cantidad'] > 1:
                                item['cantidad'] -= 1
                                item['total'] = item['cantidad'] * item['precio']
                            else:
                                st.session_state.carrito.pop(idx)
                            st.rerun()
                    with sub_b2:
                        if st.button("❌", key=f"b_quitar_{idx}", help="Quitar producto"):
                            st.session_state.carrito.pop(idx)
                            st.rerun()
                st.markdown("<div style='margin-bottom: 2px;'></div>", unsafe_allow_html=True)
        else:
            st.info("El carrito de compras está vacío. Agregue productos arriba.")
        
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
        st.markdown('<div class="lbl-celeste">Notas del pedido:</div>', unsafe_allow_html=True)
        v_notas = st.text_area("Notas", value="Los cambios se realizan únicamente por defectos de fabricación.", height=68, label_visibility="collapsed", key=f"v_txt_notas_{st.session_state.venta_form_counter}")
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with col_der:
        st.markdown('<div class="jd-card">', unsafe_allow_html=True)
        subtotal_calc = sum(item['total'] for item in st.session_state.carrito)
        
        st.markdown("**Sub Total**")
        st.markdown(f'<div class="val-subtotal">${subtotal_calc:,.2f}</div>', unsafe_allow_html=True)
        
        st.markdown('<div class="lbl-amarillo" style="font-size: 15px; margin-top: 10px;">Total</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="val-total">${subtotal_calc:,.2f}</div>', unsafe_allow_html=True)

        st.markdown(
            '<div class="lbl-amarillo" style="font-size:15px;margin-top:10px;">💳 Forma de pago</div>',
            unsafe_allow_html=True,
        )
        modo_pago_venta = st.selectbox(
            "Forma de pago",
            ["Pago completo", "Venta a crédito"],
            key=f"v_modo_pago_{st.session_state.venta_form_counter}",
            label_visibility="collapsed",
        )
        es_venta_credito = modo_pago_venta == "Venta a crédito"
        st.markdown(
            "<br>**Abono inicial / recibido (opcional)**" if es_venta_credito else "<br>**Recibido (opcional)**",
            unsafe_allow_html=True,
        )
        v_recibido = st.number_input(
            "Abono inicial" if es_venta_credito else "Recibido",
            min_value=0.0,
            value=0.0,
            step=1000.0,
            label_visibility="collapsed",
            key=f"v_num_recibido_{st.session_state.venta_form_counter}",
        )
        if es_venta_credito:
            st.caption(f"Saldo que quedará pendiente: ${max(subtotal_calc - v_recibido, 0):,.0f}")
            fecha_vencimiento_credito = st.date_input(
                "Fecha acordada de pago",
                value=obtener_tiempo_colombia().date() + datetime.timedelta(days=30),
                min_value=obtener_tiempo_colombia().date(),
                key=f"v_fecha_vencimiento_{st.session_state.venta_form_counter}",
            )
        else:
            fecha_vencimiento_credito = None

        if cfg['modo_taller'] == 1:
            st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
            st.markdown('<div class="lbl-celeste">📱 IMEI / Seriales del Equipo:</div>', unsafe_allow_html=True)
            v_imei1 = st.text_input("IMEI 1", placeholder="IMEI 1", label_visibility="collapsed", key=f"v_imei1_input_{st.session_state.venta_form_counter}")
            v_imei2 = st.text_input("IMEI 2", placeholder="IMEI 2 (Opcional)", label_visibility="collapsed", key=f"v_imei2_input_{st.session_state.venta_form_counter}")
            st.markdown('</div>', unsafe_allow_html=True)
        else:
            v_imei1, v_imei2 = "", ""

        check_prestamo = st.checkbox("¿PRESTAMO?", key=f"v_chk_prestamo_{st.session_state.venta_form_counter}")

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("VENTA", type="primary", use_container_width=True, key="v_btn_procesar_venta"):
            if not st.session_state.carrito:
                st.error("El carrito está vacío.")
            else:
                try:
                    conn = obtener_conexion()
                    cursor = conn.cursor()
                    fecha_ahora = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
                    venta_ref = obtener_tiempo_colombia().strftime("%Y%m%d%H%M%S%f")
                    cliente_venta = str(v_nombre_cliente or "").strip() or "CONSUMIDOR FINAL"
                    cedula_venta = str(v_cedula or "").strip() or "N/A"
                    telefono_venta = str(v_telefono or "").strip() or "N/A"
                    fecha_vencimiento_iso = fecha_vencimiento_credito.isoformat() if fecha_vencimiento_credito else None
                    recibido_operacion = float(v_recibido or 0.0) if es_venta_credito else (float(v_recibido or 0.0) if v_recibido > 0 else float(subtotal_calc))
                    if es_venta_credito and cliente_venta == "CONSUMIDOR FINAL":
                        raise ValueError("Para una venta a crédito debes indicar el nombre del cliente.")
                    if recibido_operacion > float(subtotal_calc):
                        raise ValueError("El abono o recibido no puede ser mayor que el total de la venta.")
                    if not es_venta_credito and recibido_operacion < float(subtotal_calc):
                        raise ValueError("El recibido es menor que el total. Selecciona 'Venta a crédito' para registrar el saldo pendiente.")

                    for itm in st.session_state.carrito:
                        if not itm.get("personalizado", False):
                            cursor.execute("UPDATE productos SET stock = stock - ? WHERE id = ? AND stock >= ?", (itm['cantidad'], itm['id'], itm['cantidad']))
                            if getattr(cursor, "rowcount", 1) == 0:
                                raise ValueError(f"Stock insuficiente para {itm['nombre']}. Actualiza el inventario antes de vender.")
                        imei1_item = str(itm.get("imei1") or v_imei1 or "")
                        imei2_item = str(itm.get("imei2") or v_imei2 or "")
                        cursor.execute(
                            "INSERT INTO ventas (codigo, nombre, cantidad, total, imei1, imei2, prestamo, notas, fecha, cliente, cedula, telefono, venta_ref, recibido, vuelto, tipo_venta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                itm['codigo'],
                                itm['nombre'],
                                itm['cantidad'],
                                itm['total'],
                                imei1_item,
                                imei2_item,
                                1 if (check_prestamo or es_venta_credito) else 0,
                                v_notas,
                                fecha_ahora,
                                cliente_venta,
                                cedula_venta,
                                telefono_venta,
                                venta_ref,
                                recibido_operacion,
                                max(recibido_operacion - subtotal_calc, 0.0),
                                "VENTA CREDITO" if es_venta_credito else "VENTA DIRECTA",
                            ),
                        )
                    saldo_credito = max(float(subtotal_calc) - recibido_operacion, 0.0)
                    if es_venta_credito:
                        estado_credito = "PAGADO" if saldo_credito <= 0 else ("ABONO PARCIAL" if recibido_operacion > 0 else "PENDIENTE")
                        cursor.execute(
                            "INSERT INTO creditos_venta (venta_ref, cliente, cedula, telefono, total, abonado, saldo, estado, fecha, actualizado, fecha_vencimiento, notas) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                venta_ref, cliente_venta, cedula_venta, telefono_venta,
                                float(subtotal_calc), recibido_operacion, saldo_credito,
                                estado_credito, fecha_ahora, fecha_ahora, fecha_vencimiento_iso, v_notas,
                            ),
                        )
                        credito_id_nuevo = cursor.lastrowid
                        if recibido_operacion > 0:
                            cursor.execute(
                                "INSERT INTO abonos_credito (credito_id, venta_ref, cliente, cedula, monto, fecha, detalle) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (
                                    credito_id_nuevo, venta_ref, cliente_venta, cedula_venta,
                                    recibido_operacion, fecha_ahora, "Abono inicial de venta a crédito",
                                ),
                            )
                        referencia_puntos_venta = f"{venta_ref}-ABONO-INICIAL"
                    else:
                        referencia_puntos_venta = venta_ref
                    if recibido_operacion > 0:
                        registrar_puntos(
                            conn,
                            cedula_venta,
                            cliente_venta,
                            telefono_venta,
                            recibido_operacion,
                            "VENTA",
                            referencia_puntos_venta,
                            f"Compra de {len(st.session_state.carrito)} artículo(s)" + (" - abono inicial" if es_venta_credito else ""),
                        )
                    conn.commit()
                    conn.close()

                    recibido_final = recibido_operacion
                    vuelto_calc = recibido_final - subtotal_calc
                    
                    st.session_state.recibo_generado = {
                        "fecha": fecha_ahora,
                        "cliente": v_nombre_cliente or "CONSUMIDOR FINAL",
                        "cedula": v_cedula or "N/A",
                        "telefono": v_telefono or "N/A",
                        "items": list(st.session_state.carrito),
                        "subtotal": subtotal_calc,
                        "recibido": recibido_final,
                        "vuelto": vuelto_calc if vuelto_calc > 0 else 0.0,
                        "imei1": v_imei1,
                        "imei2": v_imei2,
                        "notas": v_notas,
                        "tipo_pago": "VENTA A CRÉDITO" if es_venta_credito else "PAGO COMPLETO",
                        "saldo": saldo_credito,
                        "puntos_acumulados": obtener_puntos_cliente(cedula_venta, cliente_venta),
                    }
                    st.session_state.carrito = []
                    st.success("¡Venta procesada con éxito!")
                    st.rerun()
                except Exception as ex:
                    st.error(f"Error procesando venta: {ex}")

        st.markdown("<br>", unsafe_allow_html=True)
        with st.expander("💳 Créditos y abonos pendientes", expanded=False):
            st.markdown(
                "<div class='credito-panel-titulo'>💳 CONSULTAR CRÉDITOS Y REGISTRAR ABONOS</div>",
                unsafe_allow_html=True,
            )
            st.caption("Busca al cliente, selecciona una deuda pendiente y registra el abono sin salir del Módulo de Venta.")
            credito_f1, credito_f2 = st.columns(2)
            with credito_f1:
                busqueda_credito = st.text_input(
                    "Nombre o cédula del cliente",
                    placeholder="Ejemplo: Juan o 123456",
                    key="venta_busqueda_credito",
                ).strip()
            with credito_f2:
                filtro_estado_credito = st.selectbox(
                    "Mostrar créditos",
                    ["Pendientes", "Todos"],
                    key="venta_filtro_estado_credito",
                )

            conn_creditos_ui = obtener_conexion()
            cur_creditos_ui = conn_creditos_ui.cursor()
            hoy_credito_ui = obtener_tiempo_colombia().date().isoformat()
            cur_creditos_ui.execute(
                "UPDATE creditos_venta SET estado = 'VENCIDO', actualizado = ? WHERE saldo > 0 AND fecha_vencimiento IS NOT NULL AND fecha_vencimiento < ? AND estado NOT IN ('PAGADO', 'VENCIDO')",
                (obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S"), hoy_credito_ui),
            )
            conn_creditos_ui.commit()
            query_creditos = "SELECT id, venta_ref, cliente, cedula, telefono, total, abonado, saldo, estado, fecha, fecha_vencimiento FROM creditos_venta WHERE 1=1"
            params_creditos = []
            if filtro_estado_credito == "Pendientes":
                query_creditos += " AND saldo > 0"
            if busqueda_credito:
                query_creditos += " AND (LOWER(COALESCE(cliente, '')) LIKE LOWER(?) OR REPLACE(REPLACE(COALESCE(cedula, ''), ' ', ''), '-', '') LIKE ?)"
                params_creditos.extend([f"%{busqueda_credito}%", f"%{busqueda_credito.replace('-', '').replace(' ', '')}%"])
            query_creditos += " ORDER BY CASE WHEN saldo > 0 THEN 0 ELSE 1 END, fecha DESC"
            cur_creditos_ui.execute(query_creditos, tuple(params_creditos))
            creditos_ui = cur_creditos_ui.fetchall()
            conn_creditos_ui.close()

            if not creditos_ui:
                st.info("No hay créditos que coincidan con la búsqueda.")
            else:
                opciones_creditos_ui = {
                    f"{fila[2] or 'Sin nombre'} · {fila[3] or 'Sin cédula'} · Saldo ${float(fila[7] or 0):,.0f} · {fila[8]}" + (f" · Vence: {fila[10]}" if fila[10] else ""): fila
                    for fila in creditos_ui
                }
                etiqueta_credito_ui = st.selectbox(
                    "Seleccione el crédito",
                    list(opciones_creditos_ui.keys()),
                    key="venta_credito_seleccionado",
                )
                credito_seleccionado_ui = opciones_creditos_ui[etiqueta_credito_ui]
                credito_id_ui, venta_ref_ui, cliente_ui, cedula_ui, telefono_ui, total_ui, abonado_ui, saldo_ui, estado_ui, fecha_ui, fecha_vencimiento_ui = credito_seleccionado_ui
                resumen_c1, resumen_c2, resumen_c3 = st.columns(3)
                with resumen_c1:
                    st.metric("Total", f"${float(total_ui or 0):,.0f}")
                with resumen_c2:
                    st.metric("Abonado", f"${float(abonado_ui or 0):,.0f}")
                with resumen_c3:
                    st.metric("Saldo", f"${float(saldo_ui or 0):,.0f}")
                if fecha_vencimiento_ui:
                    etiqueta_vencimiento = "Vencido" if estado_ui == "VENCIDO" else "Fecha de pago"
                    st.caption(f"📅 {etiqueta_vencimiento}: **{fecha_vencimiento_ui}**")
                if float(saldo_ui or 0) > 0 and re.sub(r"\D", "", str(telefono_ui or "")):
                    mensaje_recordatorio = (
                        f"Hola {cliente_ui or 'cliente'}, le recordamos que tiene un saldo pendiente de "
                        f"${float(saldo_ui):,.0f} correspondiente a su compra. "
                        + (f"La fecha acordada de pago fue el {fecha_vencimiento_ui}. " if estado_ui == "VENCIDO" else f"La fecha acordada de pago es el {fecha_vencimiento_ui}. ")
                        + "Gracias por preferirnos."
                    )
                    telefono_recordatorio = re.sub(r"\D", "", str(telefono_ui))
                    url_recordatorio = f"https://api.whatsapp.com/send?phone=57{telefono_recordatorio}&text={quote(mensaje_recordatorio)}"
                    st.markdown(
                        f"<a href='{escape(url_recordatorio, quote=True)}' target='_blank' rel='noopener' class='credito-recordatorio'>📲 Preparar recordatorio por WhatsApp</a>",
                        unsafe_allow_html=True,
                    )
                if float(saldo_ui or 0) > 0:
                    abono_credito_ui = st.number_input(
                        "Nuevo abono",
                        min_value=0.0,
                        max_value=float(saldo_ui),
                        value=0.0,
                        step=1000.0,
                        key=f"venta_abono_credito_{credito_id_ui}",
                    )
                    if st.button("💰 Registrar abono", type="primary", use_container_width=True, key=f"btn_abono_credito_{credito_id_ui}"):
                        if abono_credito_ui <= 0:
                            st.warning("Indica un valor de abono mayor que cero.")
                        else:
                            conn_abono = obtener_conexion()
                            try:
                                cur_abono = conn_abono.cursor()
                                cur_abono.execute(
                                    "SELECT saldo, abonado, total, cliente, cedula, telefono FROM creditos_venta WHERE id = ?",
                                    (credito_id_ui,),
                                )
                                credito_actual = cur_abono.fetchone()
                                if not credito_actual:
                                    raise ValueError("El crédito ya no está disponible.")
                                saldo_actual = float(credito_actual[0] or 0)
                                abonado_actual = float(credito_actual[1] or 0)
                                total_actual = float(credito_actual[2] or 0)
                                monto_abono = float(abono_credito_ui)
                                if monto_abono <= 0 or monto_abono > saldo_actual:
                                    raise ValueError("El abono debe ser mayor que cero y no superar el saldo pendiente.")
                                fecha_abono = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
                                nuevo_abonado = abonado_actual + monto_abono
                                nuevo_saldo = max(total_actual - nuevo_abonado, 0.0)
                                nuevo_estado = "PAGADO" if nuevo_saldo <= 0 else "ABONO PARCIAL"
                                cur_abono.execute(
                                    "INSERT INTO abonos_credito (credito_id, venta_ref, cliente, cedula, monto, fecha, detalle) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                    (credito_id_ui, venta_ref_ui, credito_actual[3], credito_actual[4], monto_abono, fecha_abono, "Abono registrado desde Módulo de Venta"),
                                )
                                cur_abono.execute(
                                    "UPDATE creditos_venta SET abonado=?, saldo=?, estado=?, actualizado=? WHERE id=?",
                                    (nuevo_abonado, nuevo_saldo, nuevo_estado, fecha_abono, credito_id_ui),
                                )
                                cur_abono.execute(
                                    "UPDATE ventas SET recibido = COALESCE(recibido, 0) + ? WHERE venta_ref = ?",
                                    (monto_abono, venta_ref_ui),
                                )
                                referencia_abono_credito = f"{venta_ref_ui}-ABONO-{fecha_abono.replace('-', '').replace(':', '').replace(' ', '')}"
                                registrar_puntos(
                                    conn_abono,
                                    credito_actual[4], credito_actual[3], credito_actual[5],
                                    monto_abono, "VENTA", referencia_abono_credito,
                                    f"Abono de crédito de la venta {venta_ref_ui}",
                                )
                                conn_abono.commit()
                                st.session_state.recibo_generado = {
                                    "fecha": fecha_abono,
                                    "cliente": credito_actual[3] or "CONSUMIDOR FINAL",
                                    "cedula": credito_actual[4] or "N/A",
                                    "telefono": credito_actual[5] or "N/A",
                                    "items": [{
                                        "nombre": f"ABONO DE CRÉDITO · {venta_ref_ui}",
                                        "cantidad": 1,
                                        "total": monto_abono,
                                    }],
                                    "subtotal": total_actual,
                                    "recibido": monto_abono,
                                    "vuelto": 0.0,
                                    "imei1": "",
                                    "imei2": "",
                                    "notas": "Abono aplicado a una venta a crédito.",
                                    "tipo_pago": "ABONO DE CRÉDITO",
                                    "saldo": nuevo_saldo,
                                    "puntos_acumulados": obtener_puntos_cliente(credito_actual[4], credito_actual[3]),
                                }
                                st.success(f"Abono registrado. Nuevo saldo: ${nuevo_saldo:,.0f}.")
                                st.rerun()
                            except Exception as ex_abono:
                                conn_abono.rollback()
                                st.error(f"No se pudo registrar el abono: {ex_abono}")
                            finally:
                                conn_abono.close()
                else:
                    st.success("Este crédito ya está completamente pagado.")

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("📊 Cierre de Caja", use_container_width=True, key="v_btn_cierre_caja"):
            hoy = obtener_tiempo_colombia().strftime("%Y-%m-%d")
            conn = obtener_conexion()
            cursor = conn.cursor()
            cursor.execute("SELECT SUM(total) FROM ventas WHERE fecha LIKE ?", (hoy + '%',))
            c_ventas = cursor.fetchone()[0] or 0.0
            try:
                cursor.execute("SELECT SUM(abono) FROM ordenes_servicio WHERE fecha LIKE ?", (hoy + '%',))
                c_abonos = cursor.fetchone()[0] or 0.0
            except: c_abonos = 0.0
            conn.close()
            st.info(f"**Ventas Accesorios:** ${c_ventas:,.2f}\n\n**Abonos Taller:** ${c_abonos:,.2f}\n\n**TOTAL EN CAJA:** ${c_ventas + c_abonos:,.2f}")

        st.markdown('</div>', unsafe_allow_html=True)

    if st.session_state.recibo_generado:
        rg = st.session_state.recibo_generado

        with st.expander("🧾 VISTA PREVIA TICKET POS DE VENTA (80MM)", expanded=True):
            fecha_actual_ticket = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
            
            lineas_ticket = [
                f"==========================================",
                f"   {cfg['empresa']}",
                f"  {cfg['propietario']}",
                f" NIT/CC: {cfg['nit']}",
                f"        {cfg['direccion']}",
                f"        Cel: {cfg['telefono']}",
                f"==========================================",
                f" TICKET DE VENTA",
                f" FECHA: {fecha_actual_ticket}",
                f" TIPO: {rg.get('tipo_pago', 'PAGO COMPLETO')}",
                f"------------------------------------------",
                f" CLIENTE: {rg['cliente']}",
                f" CÉDULA:  {rg['cedula']} | TEL: {rg['telefono']}",
                f"------------------------------------------",
                f"CANT PRODUCTO                    VALOR",
                f"------------------------------------------"
            ]
            for itm in rg['items']:
                nombre_ticket = str(itm.get('nombre') or '')
                nombre_lineas = textwrap.wrap(nombre_ticket, width=18) or ['']
                lineas_ticket.append(f"{int(itm['cantidad']):>2} {nombre_lineas[0]:<18} ${float(itm['total']):,.0f}")
                for nombre_extra in nombre_lineas[1:]:
                    lineas_ticket.append(f"    {nombre_extra[:18]}")
                if itm.get('personalizado') and itm.get('descripcion_personalizada'):
                    for parrafo in str(itm['descripcion_personalizada']).splitlines():
                        for detalle_linea in textwrap.wrap(parrafo, width=36) or ['']:
                            lineas_ticket.append(f" DET: {detalle_linea}")
                if itm.get('personalizado') and itm.get('imei1'):
                    lineas_ticket.append(f" IMEI 1: {str(itm['imei1'])}")
                if itm.get('personalizado') and itm.get('imei2'):
                    lineas_ticket.append(f" IMEI 2: {str(itm['imei2'])}")
            lineas_ticket.extend([
                f"------------------------------------------",
                f" TOTAL: ${rg['subtotal']:,.0f}" if rg.get('tipo_pago') != "ABONO DE CRÉDITO" else f" TOTAL ORIGINAL: ${rg['subtotal']:,.0f}",
                f" RECIBIDO: ${rg['recibido']:,.0f}" if rg.get('tipo_pago') != "ABONO DE CRÉDITO" else f" ABONO REALIZADO: ${rg['recibido']:,.0f}",
                f" CAMBIO: ${rg['vuelto']:,.0f}",
                f" SALDO PENDIENTE: ${float(rg.get('saldo', 0) or 0):,.0f}" if rg.get('tipo_pago') in ("VENTA A CRÉDITO", "ABONO DE CRÉDITO") else "",
                f" PUNTOS ACUMULADOS: {obtener_puntos_cliente(rg['cedula'], rg['cliente'])}",
                f"==========================================",
                f" IMEI 1: {rg['imei1']}" if rg['imei1'] else "",
                f" NOTAS DEL PEDIDO:\n {rg['notas']}" if rg.get('notas') else "",
                f" {cfg['garantia']}",
                f"------------------------------------------",
                f"         ¡GRACIAS POR PREFERIRNOS!",
                f"=========================================="
            ])
            ticket_limpio = "\n".join([l for l in lineas_ticket if l is not None and l != ""])
            st.text_area("Ticket POS Venta", value=ticket_limpio.strip(), height=260, disabled=True, key="v_txt_ticket_pos_venta")
            
            logo_base64_str = ""
            if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
                try:
                    with open(cfg['logo_path'], "rb") as img_file:
                        logo_base64_str = base64.b64encode(img_file.read()).decode('utf-8')
                except:
                    logo_base64_str = ""

            col_pr1, col_pr2 = st.columns(2)
            with col_pr1:
                if st.button("🖨️ Imprimir Ticket POS", use_container_width=True, key="btn_imprimir_recibo_venta_directo"):
                    fecha_impresion_real = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
                    ticket_impresion_final = ticket_limpio.replace(fecha_actual_ticket, fecha_impresion_real)
                    
                    logo_html = f'<div style="text-align: center; margin: 0; line-height: 0;"><img src="data:image/png;base64,{logo_base64_str}" style="width: 55px; height: 55px; object-fit: contain; display: block; margin: 0 auto;" /></div>' if logo_base64_str else ''
                    components.html(f"""
                        <html>
                        <head>
                        <style>
                            @page {{
                                size: 80mm 300mm;
                                margin: 0;
                            }}
                            html, body {{
                                margin: 0;
                                padding: 0;
                                width: 80mm;
                                background-color: #ffffff;
                                height: auto !important;
                            }}
                            .print-wrapper {{
                                width: 78mm;
                                margin: 0 auto;
                                text-align: center;
                                height: auto !important;
                                padding-bottom: 0; page-break-before: avoid; page-break-after: avoid; page-break-inside: avoid; break-before: avoid; break-after: avoid; break-inside: avoid; display: block;
                            }}
                            .ticket-container {{ 
                                text-align: left; 
                                font-family: 'Courier New', Courier, monospace; 
                                font-size: 4mm;
                                line-height: 1.1; 
                                font-weight: bold; 
                                white-space: pre-wrap; 
                                overflow-wrap: anywhere;
                                word-break: break-word;
                                display: block;
                                max-width: 78mm;
                                overflow: hidden;
                                letter-spacing: 0;
                            }}
                        </style>
                        </head>
                        <body onload="setTimeout(function() {{ window.print(); }}, 250)">
                            <div class="print-wrapper">
                                {logo_html}
                                <div class="ticket-container">{ticket_impresion_final}</div>
                            </div>
                        </body>
                        </html>
                    """, height=0)
                    # No ejecutar st.rerun() aquí: destruye el iframe antes de que
                    # el navegador alcance a abrir el diálogo de impresión.
                    # El ticket se limpia con "Cerrar Ticket de Venta" después de imprimir.
            with col_pr2:
                if st.button("Cerrar Ticket de Venta", use_container_width=True, key="v_btn_cerrar_ticket"):
                    st.session_state.recibo_generado = None
                    st.session_state.carrito = []
                    st.session_state.venta_form_counter += 1
                    st.rerun()

# =========================================================
# 📊 PESTAÑA: HISTORIAL DE VENTAS
# =========================================================
if st.session_state.modulo_principal_activo == "historial":
    st.markdown('<div class="jd-card">', unsafe_allow_html=True)
    st.subheader("📊 Historial de Ventas")
    st.caption("Consulta las ventas registradas en Turso y controla los productos vendidos, clientes y totales.")

    hist_col1, hist_col2, hist_col3 = st.columns([1, 1, 2])
    with hist_col1:
        fecha_hist_desde = st.date_input(
            "Desde",
            value=datetime.date.today(),
            key="hist_fecha_desde",
        )
    with hist_col2:
        fecha_hist_hasta = st.date_input(
            "Hasta",
            value=datetime.date.today(),
            key="hist_fecha_hasta",
        )
    with hist_col3:
        texto_historial = st.text_input(
            "Buscar cliente, cédula, producto o código",
            placeholder="Ej: Juan, 123456, pantalla...",
            key="hist_busqueda_ventas",
        )

    if fecha_hist_desde > fecha_hist_hasta:
        st.warning("La fecha inicial no puede ser posterior a la fecha final.")
    else:
        conn_hist = obtener_conexion()
        query_hist = """
            SELECT
                fecha AS Fecha,
                COALESCE(NULLIF(venta_ref, ''), fecha) AS RefVenta,
                COALESCE(NULLIF(cliente, ''), 'CONSUMIDOR FINAL') AS Cliente,
                COALESCE(NULLIF(cedula, ''), 'N/A') AS Cédula,
                COALESCE(NULLIF(telefono, ''), 'N/A') AS Teléfono,
                codigo AS Código,
                nombre AS Producto,
                cantidad AS Cantidad,
                total AS Total,
                recibido AS Recibido,
                vuelto AS Cambio,
                imei1 AS IMEI,
                orden_id AS Orden,
                COALESCE(NULLIF(tipo_venta, ''), 'VENTA DIRECTA') AS Tipo,
                CASE WHEN prestamo = 1 THEN 'Sí' ELSE 'No' END AS Préstamo,
                notas AS Notas
            FROM ventas
            WHERE fecha >= ? AND fecha <= ?
        """
        params_hist = [
            fecha_hist_desde.strftime("%Y-%m-%d") + " 00:00:00",
            fecha_hist_hasta.strftime("%Y-%m-%d") + " 23:59:59",
        ]
        texto_historial_limpio = texto_historial.strip()
        if texto_historial_limpio:
            query_hist += " AND (cliente LIKE ? OR cedula LIKE ? OR nombre LIKE ? OR codigo LIKE ?)"
            busqueda_hist = f"%{texto_historial_limpio}%"
            params_hist.extend([busqueda_hist] * 4)
        query_hist += " ORDER BY fecha DESC, id DESC"
        df_historial = consultar_dataframe(conn_hist, query_hist, params_hist)
        conn_hist.close()

        if df_historial.empty:
            st.info("No hay ventas registradas en el periodo o filtro seleccionado.")
        else:
            total_historial = float(pd.to_numeric(df_historial["Total"], errors="coerce").fillna(0).sum())
            unidades_historial = int(pd.to_numeric(df_historial["Cantidad"], errors="coerce").fillna(0).sum())
            resumen_h1, resumen_h2, resumen_h3 = st.columns(3)
            with resumen_h1:
                st.metric("Registros de venta", len(df_historial))
            with resumen_h2:
                st.metric("Unidades vendidas", unidades_historial)
            with resumen_h3:
                st.metric("Total vendido", f"${total_historial:,.2f}")

            df_historial["Total"] = pd.to_numeric(df_historial["Total"], errors="coerce").fillna(0)
            df_historial["Recibido"] = pd.to_numeric(df_historial["Recibido"], errors="coerce").fillna(0)
            df_historial["Cambio"] = pd.to_numeric(df_historial["Cambio"], errors="coerce").fillna(0)
            st.dataframe(
                df_historial,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Total": st.column_config.NumberColumn("Total", format="$ %.2f"),
                    "Cantidad": st.column_config.NumberColumn("Cantidad", format="%d"),
                },
            )

            st.markdown("##### 🧾 Reimprimir recibo de una venta")
            ventas_disponibles = {}
            for ref_venta, grupo_venta in df_historial.groupby("RefVenta", sort=False):
                primera_fila = grupo_venta.iloc[0]
                total_venta = float(grupo_venta["Total"].sum())
                cliente_venta = primera_fila["Cliente"] or "CONSUMIDOR FINAL"
                etiqueta_venta = (
                    f"{primera_fila['Fecha']} — {cliente_venta} — "
                    f"${total_venta:,.2f}"
                )
                ventas_disponibles[etiqueta_venta] = (ref_venta, grupo_venta.copy())

            venta_seleccionada = st.selectbox(
                "Seleccione la venta completa que desea reimprimir:",
                options=list(ventas_disponibles.keys()),
                key="hist_venta_seleccionada",
            )
            if st.button("🖨️ Reimprimir recibo completo", type="primary", use_container_width=True, key="hist_reimprimir_venta"):
                _, venta_rows = ventas_disponibles[venta_seleccionada]
                primera_fila = venta_rows.iloc[0]
                total_reimpresion = float(venta_rows["Total"].sum())
                recibido_reimpresion = float(primera_fila["Recibido"] or total_reimpresion)
                cambio_reimpresion = float(primera_fila["Cambio"] or 0.0)
                puntos_reimpresion = obtener_puntos_cliente(primera_fila["Cédula"], primera_fila["Cliente"])
                lineas_reimpresion = [
                    "==========================================",
                    f"   {cfg['empresa']}",
                    f"  {cfg['propietario']}",
                    f" NIT/CC: {cfg['nit']}",
                    f"        {cfg['direccion']}",
                    f"        Cel: {cfg['telefono']}",
                    "==========================================",
                    " TICKET DE VENTA - COPIA",
                    f" FECHA: {primera_fila['Fecha']}",
                    "------------------------------------------",
                    f" CLIENTE: {primera_fila['Cliente'] or 'CONSUMIDOR FINAL'}",
                    f" CÉDULA:  {primera_fila['Cédula'] or 'N/A'} | TEL: {primera_fila['Teléfono'] or 'N/A'}",
                    "------------------------------------------",
                    "CANT PRODUCTO                    VALOR",
                    "------------------------------------------",
                ]
                for _, item_venta in venta_rows.iterrows():
                    lineas_reimpresion.append(
                        f"{int(item_venta['Cantidad']):>2} {str(item_venta['Producto'])[:18]:<18} ${float(item_venta['Total']):,.0f}"
                    )
                lineas_reimpresion.extend([
                    "------------------------------------------",
                    f" TOTAL: ${total_reimpresion:,.0f}",
                    f" RECIBIDO: ${recibido_reimpresion:,.0f}",
                    f" CAMBIO: ${cambio_reimpresion:,.0f}",
                    f" PUNTOS ACUMULADOS: {puntos_reimpresion}",
                    "==========================================",
                    f" IMEI 1: {primera_fila['IMEI']}" if primera_fila['IMEI'] else "",
                    f" NOTAS DEL PEDIDO:\n {primera_fila['Notas']}" if primera_fila['Notas'] else "",
                    f" {cfg['garantia']}",
                    "------------------------------------------",
                    "         ¡GRACIAS POR PREFERIRNOS!",
                    "==========================================",
                ])
                ticket_reimpresion = "\n".join(lineas_reimpresion)
                logo_reimpresion = ""
                if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
                    try:
                        with open(cfg['logo_path'], "rb") as archivo_logo:
                            logo_reimpresion = base64.b64encode(archivo_logo.read()).decode("utf-8")
                    except Exception:
                        logo_reimpresion = ""
                logo_reimpresion_html = (
                    f'<div style="text-align:center;margin:2px 0 6px 0;">'
                    f'<img src="data:image/png;base64,{logo_reimpresion}" style="width:90px;height:90px;object-fit:contain;display:block;margin:0 auto;" /></div>'
                    if logo_reimpresion else ""
                )
                components.html(f"""
                    <html><head><style>
                        @page {{ size: 80mm 300mm; margin: 0; }}
                        html, body {{ margin: 0; padding: 0; width: 80mm; background: #fff; height: auto !important; }}
                        .print-wrapper {{ width: 78mm; margin: 0 auto; text-align: center; padding-bottom: 0; page-break-before: avoid; page-break-after: avoid; page-break-inside: avoid; break-before: avoid; break-after: avoid; break-inside: avoid; display: block; }}
                        .ticket-container {{ text-align: left; font-family: 'Courier New', Courier, monospace; font-size: 4mm; line-height: 1.1; font-weight: bold; color: #000; white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; display: block; width: 100%; max-width: 78mm; overflow: hidden; box-sizing: border-box; letter-spacing: 0; }}
                    </style></head>
                    <body onload="setTimeout(function() {{ window.print(); }}, 250)">
                        <div class="print-wrapper">{logo_reimpresion_html}<div class="ticket-container">{escape(ticket_reimpresion)}</div></div>
                    </body></html>
                """, height=0)
            st.download_button(
                "📥 Descargar historial en CSV",
                data=df_historial.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"historial_ventas_{fecha_hist_desde}_{fecha_hist_hasta}.csv",
                mime="text/csv",
                use_container_width=True,
                key="descargar_historial_ventas",
            )
    st.markdown('</div>', unsafe_allow_html=True)

# =========================================================
# ⭐ PESTAÑA: PUNTOS DE CLIENTES
# =========================================================
if st.session_state.modulo_principal_activo == "puntos":
    st.markdown('<div class="jd-card">', unsafe_allow_html=True)
    st.subheader("⭐ Puntos de Clientes")
    st.caption("2 puntos por cada $10.000 efectivamente pagados en ventas y abonos de reparaciones.")
    st.info("Cada punto equivale a $100 de bonificación. Por ejemplo: 100 puntos = $10.000.")
    filtro_puntos_col1, filtro_puntos_col2 = st.columns([1, 2])
    with filtro_puntos_col1:
        criterio_busqueda_puntos = st.selectbox(
            "Filtrar búsqueda por",
            ["Nombre", "Número de cédula"],
            key="criterio_busqueda_puntos",
        )
    with filtro_puntos_col2:
        busqueda_puntos = st.text_input(
            f"Buscar por {criterio_busqueda_puntos.lower()}",
            placeholder=(
                "Escribe el nombre del cliente..."
                if criterio_busqueda_puntos == "Nombre"
                else "Escribe el número de cédula..."
            ),
            key="buscar_cedula_puntos",
        ).strip()
    conn_puntos_ui = obtener_conexion()
    cur_puntos_ui = conn_puntos_ui.cursor()
    reconstruir_saldos_puntos(conn_puntos_ui)
    cur_puntos_ui.execute(
        "SELECT cedula, cliente, telefono, puntos_disponibles, actualizado FROM clientes_puntos ORDER BY puntos_disponibles DESC, cliente ASC"
    )
    filas_puntos = cur_puntos_ui.fetchall()
    conn_puntos_ui.close()

    with st.expander("🔗 Unificar o corregir cliente", expanded=False):
        st.caption("Selecciona dos registros de la misma persona para sumar sus puntos y conservar todos sus movimientos.")
        if len(filas_puntos) < 2:
            st.info("Se necesitan al menos dos registros para unificar.")
        else:
            opciones_unificacion = {
                f"{fila[1] or 'Sin nombre'} · {fila[0]} · {int(fila[3] or 0)} puntos": str(fila[0])
                for fila in filas_puntos
            }
            etiquetas_unificacion = list(opciones_unificacion.keys())
            col_uni1, col_uni2 = st.columns(2)
            with col_uni1:
                registro_uni_a = st.selectbox("Primer registro", etiquetas_unificacion, key="unificar_registro_a")
            with col_uni2:
                registro_uni_b = st.selectbox("Segundo registro", etiquetas_unificacion, index=min(1, len(etiquetas_unificacion) - 1), key="unificar_registro_b")
            claves_uni = [opciones_unificacion[registro_uni_a], opciones_unificacion[registro_uni_b]]
            fila_destino_uni = next((fila for fila in filas_puntos if str(fila[0]) == claves_uni[0]), filas_puntos[0])
            # La clave incluye el registro seleccionado para evitar que Streamlit
            # conserve los datos del cliente anterior al cambiar el selectbox.
            clave_formulario_uni = re.sub(r"[^a-zA-Z0-9_]", "_", str(claves_uni[0]))
            uni_nombre = st.text_input(
                "Nombre correcto del cliente",
                value=str(fila_destino_uni[1] or ""),
                key=f"unificar_nombre_final_{clave_formulario_uni}",
            )
            uni_cedula = st.text_input(
                "Cédula correcta (déjala vacía si no tiene)",
                value="" if str(fila_destino_uni[0]).startswith("NOMBRE:") else str(fila_destino_uni[0]),
                key=f"unificar_cedula_final_{clave_formulario_uni}",
            )
            uni_telefono = st.text_input(
                "Teléfono correcto",
                value=str(fila_destino_uni[2] or ""),
                key=f"unificar_telefono_final_{clave_formulario_uni}",
            )
            confirmar_uni = st.checkbox("Confirmo que los dos registros pertenecen a la misma persona", key="confirmar_unificacion")
            if st.button("🔗 Unificar puntos y movimientos", type="primary", use_container_width=True, key="btn_unificar_clientes"):
                if not confirmar_uni:
                    st.warning("Marca la confirmación antes de unificar.")
                elif claves_uni[0] == claves_uni[1]:
                    st.error("Selecciona dos registros diferentes.")
                else:
                    conn_uni = obtener_conexion()
                    try:
                        exito_uni, mensaje_uni = unificar_clientes_puntos(
                            conn_uni, claves_uni, uni_cedula, uni_nombre, uni_telefono
                        )
                    finally:
                        conn_uni.close()
                    if exito_uni:
                        st.success(mensaje_uni)
                        st.rerun()
                    else:
                        st.error(mensaje_uni)

    with st.expander("🛠️ Corrección manual de puntos", expanded=False):
        st.caption("Usa esta opción solo para corregir errores administrativos. No modifica ventas, órdenes ni recibos.")
        opciones_correccion = {"➕ Nuevo cliente": ""}
        for fila in filas_puntos:
            opciones_correccion[f"{fila[1] or 'Sin nombre'} · {fila[0]} · {int(fila[3] or 0)} puntos"] = str(fila[0])
        etiquetas_correccion = list(opciones_correccion.keys())
        seleccion_correccion = st.selectbox("Cliente que recibirá la corrección", etiquetas_correccion, key="correccion_cliente_seleccionado")
        clave_correccion = opciones_correccion[seleccion_correccion]
        fila_correccion = next((fila for fila in filas_puntos if str(fila[0]) == clave_correccion), ("", "", "", 0, ""))
        base_correccion = re.sub(r"[^a-zA-Z0-9_]", "_", clave_correccion or "nuevo")
        nombre_correccion = st.text_input("Nombre del cliente", value=str(fila_correccion[1] or ""), key=f"correccion_nombre_{base_correccion}")
        cedula_correccion = st.text_input("Cédula (déjala vacía si no tiene)", value="" if str(clave_correccion).startswith("NOMBRE:") else str(clave_correccion or ""), key=f"correccion_cedula_{base_correccion}")
        telefono_correccion = st.text_input("Teléfono", value=str(fila_correccion[2] or ""), key=f"correccion_telefono_{base_correccion}")
        ajuste_correccion = st.number_input("Puntos a ajustar (usa negativo para retirar)", min_value=-100000, max_value=100000, value=0, step=1, key=f"correccion_ajuste_{base_correccion}")
        motivo_correccion = st.text_input("Motivo", placeholder="Ejemplo: recuperar 20 puntos de Fray por corrección de cliente", key=f"correccion_motivo_{base_correccion}")
        confirmar_correccion = st.checkbox("Confirmo que esta corrección es correcta", key=f"confirmar_correccion_{base_correccion}")
        if st.button("🛠️ Aplicar corrección administrativa", type="primary", use_container_width=True, key="btn_aplicar_correccion_puntos"):
            if not confirmar_correccion:
                st.warning("Marca la confirmación antes de aplicar la corrección.")
            else:
                conn_corr = obtener_conexion()
                try:
                    exito_corr, mensaje_corr = ajustar_puntos_cliente(
                        conn_corr, cedula_correccion, nombre_correccion, telefono_correccion, ajuste_correccion, motivo_correccion
                    )
                finally:
                    conn_corr.close()
                if exito_corr:
                    st.success(mensaje_corr)
                    st.rerun()
                else:
                    st.error(mensaje_corr)

    # Agrupa registros antiguos por nombre y teléfono, conservando una sola tarjeta
    # aunque antes se hubieran guardado con cédula y luego por nombre.
    grupos_puntos = []
    for fila in filas_puntos:
        clave_fila, nombre_fila, telefono_fila, puntos_fila, actualizado_fila = fila
        nombre_norm = normalizar_nombre_consulta(nombre_fila)
        telefono4 = re.sub(r"\D", "", str(telefono_fila or ""))[-4:]
        grupo_encontrado = None
        for grupo in grupos_puntos:
            mismo_identificador = str(clave_fila) == str(grupo["cedula"])
            mismo_nombre_telefono = (
                nombre_norm and nombre_norm == grupo["nombre_norm"] and
                telefono4 and telefono4 == grupo["telefono4"]
            )
            if mismo_identificador or mismo_nombre_telefono:
                grupo_encontrado = grupo
                break
        if grupo_encontrado is None:
            grupos_puntos.append({
                "cedula": str(clave_fila),
                "nombre": nombre_fila or "Cliente sin nombre",
                "nombre_norm": nombre_norm,
                "telefono": telefono_fila or "N/A",
                "telefono4": telefono4,
                "puntos": int(puntos_fila or 0),
                "actualizado": actualizado_fila,
                "claves": [str(clave_fila)],
            })
        else:
            grupo_encontrado["puntos"] += int(puntos_fila or 0)
            grupo_encontrado["claves"].append(str(clave_fila))
            if str(clave_fila) and not str(clave_fila).startswith("NOMBRE:"):
                grupo_encontrado["cedula"] = str(clave_fila)
            if (not grupo_encontrado["telefono"] or grupo_encontrado["telefono"] == "N/A") and telefono_fila:
                grupo_encontrado["telefono"] = telefono_fila

    if busqueda_puntos:
        if criterio_busqueda_puntos == "Nombre":
            termino = normalizar_nombre_consulta(busqueda_puntos)
            grupos_puntos = [
                grupo for grupo in grupos_puntos
                if termino in normalizar_nombre_consulta(grupo["nombre"])
            ]
        else:
            digitos_termino = re.sub(r"\D", "", busqueda_puntos)
            grupos_puntos = [
                grupo for grupo in grupos_puntos
                if digitos_termino in re.sub(r"\D", "", str(grupo["cedula"]))
            ]

    if not grupos_puntos:
        st.info("Todavía no hay clientes con puntos acumulados.")
    else:
        for indice_grupo, grupo in enumerate(grupos_puntos):
            valor_ui = float(grupo["puntos"] or 0) * VALOR_POR_PUNTO
            p_col1, p_col2, p_col3 = st.columns([2, 1, 1])
            with p_col1:
                st.markdown(f"**{grupo['nombre']}**  ")
                identificador_ui = "Sin cédula (unificado por nombre)" if str(grupo["cedula"]).startswith("NOMBRE:") else f"Cédula: {grupo['cedula']}"
                st.caption(f"{identificador_ui} · Tel: {grupo['telefono']}")
            with p_col2:
                st.metric("Puntos", int(grupo["puntos"]))
            with p_col3:
                st.metric("Valor", f"${valor_ui:,.0f}")
            with st.container(key=f"redimir_puntos_{indice_grupo}"):
                with st.expander("🎁 Redimir puntos", expanded=False):
                    max_redimir = max(int(grupo["puntos"] or 0), 0)
                    puntos_redimir = st.number_input(
                        "¿Cuántos puntos desea redimir?",
                        min_value=1 if max_redimir > 0 else 0,
                        max_value=max_redimir,
                        value=1 if max_redimir > 0 else 0,
                        step=1,
                        key=f"puntos_redimir_{indice_grupo}",
                    )
                    if max_redimir > 0:
                        st.caption(f"Equivale a ${int(puntos_redimir or 0) * VALOR_POR_PUNTO:,.0f} de descuento.")
                    if st.button("✅ Confirmar redención", key=f"confirmar_redencion_{indice_grupo}"):
                        conn_redimir = obtener_conexion()
                        try:
                            exito_redimir, mensaje_redimir = redimir_puntos_cliente(
                                conn_redimir,
                                grupo["claves"],
                                puntos_redimir,
                                grupo["nombre"],
                                grupo["telefono"],
                            )
                        finally:
                            conn_redimir.close()
                        if exito_redimir:
                            st.success(mensaje_redimir)
                            st.rerun()
                        else:
                            st.error(mensaje_redimir)
            if st.button("👁️ Ver movimientos", key=f"ver_movimientos_puntos_unificado_{indice_grupo}"):
                conn_mov_ui = obtener_conexion()
                cur_mov_ui = conn_mov_ui.cursor()
                marcadores = ",".join("?" for _ in grupo["claves"])
                cur_mov_ui.execute(
                    f"SELECT fecha, tipo_movimiento, puntos, valor_pagado, detalle FROM movimientos_puntos WHERE cedula IN ({marcadores}) ORDER BY id DESC",
                    tuple(grupo["claves"]),
                )
                movimientos_ui = cur_mov_ui.fetchall()
                conn_mov_ui.close()
                if movimientos_ui:
                    st.dataframe(
                        pd.DataFrame(movimientos_ui, columns=["Fecha", "Tipo", "Puntos", "Valor pagado", "Detalle"]),
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    st.info("Este cliente todavía no tiene movimientos registrados.")
            st.markdown("---")
    st.markdown('</div>', unsafe_allow_html=True)

# =========================================================
# 📦 PESTAÑA: INVENTARIO
# =========================================================
if st.session_state.modulo_principal_activo == "inventario":
    st.markdown('<div class="jd-card">', unsafe_allow_html=True)
    st.markdown("##### 🔍 BUSCAR PRODUCTO")
    inv_busqueda = st.text_input("Nombre o código...", placeholder="Nombre o código...", label_visibility="collapsed", key="inv_busq_input")

    conn_inv_sel = obtener_conexion()
    cur_inv_sel = conn_inv_sel.cursor()
    if inv_busqueda:
        cur_inv_sel.execute(
            "SELECT id, codigo, nombre, precio_compra, precio_venta, stock, proveedor, categoria "
            "FROM productos WHERE nombre LIKE ? OR codigo LIKE ? ORDER BY categoria ASC, nombre ASC",
            (f"%{inv_busqueda}%", f"%{inv_busqueda}%")
        )
    else:
        cur_inv_sel.execute(
            "SELECT id, codigo, nombre, precio_compra, precio_venta, stock, proveedor, categoria "
            "FROM productos ORDER BY categoria ASC, nombre ASC"
        )
    productos_encontrados = cur_inv_sel.fetchall()
    conn_inv_sel.close()

    @st.dialog("📦 Ficha del producto", width="large")
    def mostrar_ficha_producto(producto_id):
        conn_ficha = obtener_conexion()
        cur_ficha = conn_ficha.cursor()
        cur_ficha.execute(
            "SELECT id, codigo, nombre, precio_compra, precio_venta, stock, proveedor, categoria FROM productos WHERE id = ?",
            (producto_id,),
        )
        ficha = cur_ficha.fetchone()
        conn_ficha.close()

        if not ficha:
            st.error("El producto ya no existe en el inventario.")
            return

        st.markdown(f"### 📦 {ficha[2]}")
        st.caption(f"ID del producto: {ficha[0]} · Los cambios se aplican sobre este mismo registro.")
        ficha_col1, ficha_col2 = st.columns(2)
        with ficha_col1:
            ficha_codigo = st.text_input("Código", value=str(ficha[1] or ""), key=f"ficha_codigo_{producto_id}")
            ficha_nombre = st.text_input("Nombre", value=str(ficha[2] or ""), key=f"ficha_nombre_{producto_id}")
            ficha_compra = st.number_input("Precio de compra", min_value=0.0, value=float(ficha[3] or 0), step=100.0, key=f"ficha_compra_{producto_id}")
            ficha_venta = st.number_input("Precio de venta", min_value=0.0, value=float(ficha[4] or 0), step=100.0, key=f"ficha_venta_{producto_id}")
        with ficha_col2:
            # Streamlit no admite un valor inicial menor que min_value.
            # Si un registro antiguo quedó con stock negativo, lo mostramos como 0
            # para que el usuario pueda corregirlo y guardarlo desde esta ficha.
            try:
                stock_guardado = int(ficha[5] or 0)
            except (TypeError, ValueError):
                stock_guardado = 0
            stock_inicial_seguro = max(stock_guardado, 0)
            if stock_guardado < 0:
                st.warning(f"Este producto tenía stock negativo ({stock_guardado}). Se mostrará como 0; guarda la ficha para corregirlo.")
            ficha_stock = st.number_input("Stock", min_value=0, value=stock_inicial_seguro, step=1, key=f"ficha_stock_{producto_id}")
            ficha_proveedor = st.text_input("Proveedor", value=str(ficha[6] or ""), key=f"ficha_proveedor_{producto_id}")
            ficha_categoria = st.text_input("Categoría", value=str(ficha[7] or ""), key=f"ficha_categoria_{producto_id}")

        guardar_ficha = st.button("💾 Guardar cambios del producto", type="primary", use_container_width=True, key=f"ficha_guardar_{producto_id}")
        if guardar_ficha:
            if not ficha_nombre.strip():
                st.error("El nombre del producto es obligatorio.")
            else:
                conn_guardar_ficha = obtener_conexion()
                cur_guardar_ficha = conn_guardar_ficha.cursor()
                cur_guardar_ficha.execute(
                    "UPDATE productos SET codigo=?, nombre=?, precio_compra=?, precio_venta=?, stock=?, proveedor=?, categoria=? WHERE id=?",
                    (ficha_codigo.strip(), ficha_nombre.strip(), float(ficha_compra), float(ficha_venta), int(ficha_stock), ficha_proveedor.strip().upper(), ficha_categoria.strip().upper(), producto_id),
                )
                conn_guardar_ficha.commit()
                conn_guardar_ficha.close()
                st.success("Producto actualizado correctamente, sin crear duplicados.")
                st.rerun()

        st.markdown("---")
        clave_confirmar_eliminacion = f"confirmar_eliminar_producto_{producto_id}"
        mostrar_confirmacion_eliminacion = st.session_state.get(clave_confirmar_eliminacion, False)
        if not mostrar_confirmacion_eliminacion:
            if st.button("🗑️ Eliminar este producto", use_container_width=True, key=f"ficha_eliminar_{producto_id}"):
                st.session_state[clave_confirmar_eliminacion] = True
                mostrar_confirmacion_eliminacion = True

        if mostrar_confirmacion_eliminacion:
            st.warning(f"¿Confirmas eliminar definitivamente **{ficha[2]}** del inventario?")
            confirmar_col, cancelar_col = st.columns(2)
            with confirmar_col:
                confirmar_eliminacion_ficha = st.button(
                    "✅ Sí, eliminar definitivamente",
                    type="primary",
                    use_container_width=True,
                    key=f"ficha_confirmar_eliminar_{producto_id}",
                )
            with cancelar_col:
                cancelar_eliminacion_ficha = st.button(
                    "Cancelar",
                    use_container_width=True,
                    key=f"ficha_cancelar_eliminar_{producto_id}",
                )

            if confirmar_eliminacion_ficha:
                conn_eliminar_ficha = obtener_conexion()
                cur_eliminar_ficha = conn_eliminar_ficha.cursor()
                cur_eliminar_ficha.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
                conn_eliminar_ficha.commit()
                conn_eliminar_ficha.close()
                st.session_state.pop(clave_confirmar_eliminacion, None)
                st.success("Producto eliminado correctamente del inventario.")
                st.rerun()
            elif cancelar_eliminacion_ficha:
                st.session_state.pop(clave_confirmar_eliminacion, None)
                st.rerun()

    col_inv_izq, col_inv_der = st.columns([1, 2])

    with col_inv_izq:
        st.markdown("##### GESTIÓN DE INVENTARIO")
        if productos_encontrados:
            opciones_edicion = [
                f"{p[2]} — Código: {p[1] or 'N/A'} — Stock actual: {p[5] or 0}"
                for p in productos_encontrados
            ]
            producto_edicion = st.selectbox(
                "Producto encontrado",
                options=["-- Seleccione el producto a editar --"] + opciones_edicion,
                key="inv_producto_edicion"
            )
            if st.button("📄 Ver ficha del producto", use_container_width=True, key="inv_btn_cargar"):
                if producto_edicion != "-- Seleccione el producto a editar --":
                    producto_idx = opciones_edicion.index(producto_edicion)
                    producto = productos_encontrados[producto_idx]
                    mostrar_ficha_producto(producto[0])
                else:
                    st.warning("Seleccione un producto para abrir su ficha.")

            if st.button("🗑️ Eliminar producto seleccionado", use_container_width=True, key="inv_btn_eliminar"):
                if producto_edicion != "-- Seleccione el producto a editar --":
                    producto_idx = opciones_edicion.index(producto_edicion)
                    producto = productos_encontrados[producto_idx]
                    st.session_state.inv_eliminar_id = producto[0]
                    st.session_state.inv_eliminar_nombre = producto[2]
                    st.rerun()
                else:
                    st.warning("Seleccione un producto antes de eliminarlo.")

            if st.session_state.get("inv_eliminar_id"):
                nombre_eliminar = st.session_state.get("inv_eliminar_nombre", "este producto")
                st.warning(f"¿Confirma eliminar definitivamente: {nombre_eliminar}?")
                confirmar_eliminacion = st.button("✅ Sí, eliminar definitivamente", key="inv_btn_confirmar_eliminar")
                cancelar_eliminacion = st.button("Cancelar", key="inv_btn_cancelar_eliminar")
                if confirmar_eliminacion:
                    conn_eliminar = obtener_conexion()
                    cur_eliminar = conn_eliminar.cursor()
                    cur_eliminar.execute("DELETE FROM productos WHERE id = ?", (st.session_state.inv_eliminar_id,))
                    conn_eliminar.commit()
                    conn_eliminar.close()
                    st.session_state.pop("inv_eliminar_id", None)
                    st.session_state.pop("inv_eliminar_nombre", None)
                    st.session_state.pop("inv_producto_id", None)
                    st.success("¡Producto eliminado correctamente!")
                    st.rerun()
                elif cancelar_eliminacion:
                    st.session_state.pop("inv_eliminar_id", None)
                    st.session_state.pop("inv_eliminar_nombre", None)
                    st.rerun()

        inv_codigo = st.text_input("Código", placeholder="Código", label_visibility="collapsed", key="inv_cod")
        inv_nombre = st.text_input("Nombre", placeholder="Nombre", label_visibility="collapsed", key="inv_nom")
        inv_compra = st.text_input("Precio Compra", placeholder="Precio Compra", label_visibility="collapsed", key="inv_com")
        inv_venta = st.text_input("Precio Venta", placeholder="Precio Venta", label_visibility="collapsed", key="inv_ven")
        inv_stock = st.text_input("Stock", placeholder="Stock", label_visibility="collapsed", key="inv_stk")
        inv_prov = st.text_input("Proveedor", placeholder="Proveedor", label_visibility="collapsed", key="inv_prov")
        inv_cat = st.text_input("Categoría", placeholder="Categoría", label_visibility="collapsed", key="inv_cat")

        b_col_1, b_col_2 = st.columns(2)
        with b_col_1:
            btn_guardar_inv = st.button("Guardar", use_container_width=True, key="inv_btn_guardar")
        with b_col_2:
            btn_actualizar_inv = st.button("Actualizar", use_container_width=True, key="inv_btn_act")

        b_col_3, b_col_4 = st.columns(2)
        with b_col_3:
            btn_limpiar_inv = st.button("Limpiar", use_container_width=True, key="inv_btn_limp")
        with b_col_4:
            pass

        st.markdown("---")
        st.markdown('<div class="lbl-celeste">📂 Importar Archivo Excel (.xlsx):</div>', unsafe_allow_html=True)
        archivo_subido = st.file_uploader("Cargar archivo", type=["xlsx", "xls", "csv", "html", "htm"], key="uploader_inventario_general", label_visibility="collapsed")

        st.markdown("---")
        st.markdown('<div class="lbl-celeste">📊 Exportar Inventario:</div>', unsafe_allow_html=True)
        try:
            conn_exp = obtener_conexion()
            df_export = consultar_dataframe(
                conn_exp,
                "SELECT codigo as Código, nombre as Nombre, precio_compra as 'Precio Compra', "
                "precio_venta as 'Precio Venta', stock as Stock, proveedor as Proveedor, "
                "categoria as Categoría FROM productos ORDER BY categoria ASC, nombre ASC",
            )
            conn_exp.close()

            if not df_export.empty:
                output = io.BytesIO()
                with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                    df_export.to_excel(writer, index=False, sheet_name='Inventario')
                processed_data = output.getvalue()

                st.download_button(
                    label="📥 Descargar Inventario en Excel",
                    data=processed_data,
                    file_name=f"inventario_jadithcell_{obtener_tiempo_colombia().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
        except Exception as e:
            st.error(f"Error preparando exportación: {e}")

        conn_db = obtener_conexion()
        cur_db = conn_db.cursor()

        if archivo_subido is not None:
            archivo_bytes = archivo_subido.getvalue()
            archivo_id = hashlib.sha256(archivo_bytes).hexdigest()
            archivo_ya_procesado = st.session_state.get("inventario_importado_id") == archivo_id

            if not archivo_ya_procesado:
                nombre_archivo = archivo_subido.name.lower()
                try:
                    importados = 0
                    if nombre_archivo.endswith((".xlsx", ".xls")):
                        # Usar BytesIO permite leer dos veces el archivo sin depender del cursor interno.
                        datos_excel = io.BytesIO(archivo_bytes)
                        df_raw = pd.read_excel(datos_excel, header=None, engine="openpyxl")
                        fila_inicio = 0
                        for idx, row in df_raw.iterrows():
                            fila_str = str(row.values).lower()
                            if 'código' in fila_str or 'codigo' in fila_str or 'nombre' in fila_str:
                                fila_inicio = idx + 1
                                break

                        datos_excel.seek(0)
                        df_datos = pd.read_excel(datos_excel, skiprows=fila_inicio, header=None, engine="openpyxl")
                        cur_db.execute("DELETE FROM productos")

                        for _, row in df_datos.iterrows():
                            try:
                                val_codigo = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
                                if not val_codigo or val_codigo.lower() == "nan" or val_codigo.lower() in ("código", "codigo"):
                                    continue

                                c_code = val_codigo
                                c_name = str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else ""
                                if not c_name or c_name.lower() == "nan":
                                    continue

                                def limpiar_entero(v):
                                    try:
                                        if pd.isna(v):
                                            return 0
                                        return int(float(str(v).replace('$', '').replace(',', '.')))
                                    except Exception:
                                        return 0

                                c_comp = limpiar_entero(row.iloc[2])
                                c_vent = limpiar_entero(row.iloc[3])
                                try:
                                    c_stk = int(row.iloc[4]) if pd.notna(row.iloc[4]) else 0
                                except Exception:
                                    c_stk = 0

                                c_prov = str(row.iloc[7]).strip().upper() if len(row) > 7 and pd.notna(row.iloc[7]) and str(row.iloc[7]).lower() != "nan" else ""
                                c_cate = str(row.iloc[8]).strip().upper() if len(row) > 8 and pd.notna(row.iloc[8]) and str(row.iloc[8]).lower() != "nan" else "GENERAL"

                                cur_db.execute(
                                    "INSERT INTO productos (codigo, nombre, precio_compra, precio_venta, stock, proveedor, categoria) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                    (c_code, c_name, c_comp, c_vent, c_stk, c_prov, c_cate),
                                )
                                importados += 1
                            except Exception:
                                pass

                    conn_db.commit()
                    st.session_state["inventario_importado_id"] = archivo_id
                    st.success(f"¡Inventario importado con éxito! {importados} productos cargados.")
                    st.rerun()
                except Exception as err:
                    try:
                        conn_db.rollback()
                    except Exception:
                        pass
                    st.error(f"Error procesando el archivo: {err}")
            else:
                st.info("Este archivo ya fue importado. Selecciona otro archivo para cargarlo nuevamente.")

        if btn_limpiar_inv:
            for clave_inventario in (
                "inv_producto_id", "inv_ficha_abierta", "inv_cod", "inv_nom",
                "inv_com", "inv_ven", "inv_stk", "inv_prov", "inv_cat",
            ):
                st.session_state.pop(clave_inventario, None)
            st.rerun()

        if btn_guardar_inv:
            if inv_nombre:
                try:
                    c_val = int(float(inv_compra)) if inv_compra else 0
                    v_val = int(float(inv_venta)) if inv_venta else 0
                    s_val = int(inv_stock) if inv_stock else 0
                    producto_id_edicion = st.session_state.get("inv_producto_id")
                    if producto_id_edicion:
                        # Si el producto fue cargado desde la búsqueda, Guardar
                        # también debe modificar ese registro, nunca duplicarlo.
                        cur_db.execute("UPDATE productos SET codigo=?, nombre=?, precio_compra=?, precio_venta=?, stock=?, proveedor=?, categoria=? WHERE id=?",
                                       (inv_codigo, inv_nombre, c_val, v_val, s_val, inv_prov.upper(), inv_cat.upper(), producto_id_edicion))
                        mensaje_guardado = "¡Producto actualizado exitosamente!"
                    else:
                        # Evitar duplicados incluso si se pulsa Guardar con una
                        # referencia que ya existe en la base de datos.
                        if inv_codigo:
                            cur_db.execute("SELECT id FROM productos WHERE codigo = ? LIMIT 1", (inv_codigo,))
                        else:
                            cur_db.execute("SELECT id FROM productos WHERE nombre = ? LIMIT 1", (inv_nombre,))
                        producto_existente = cur_db.fetchone()
                        if producto_existente:
                            cur_db.execute("UPDATE productos SET codigo=?, nombre=?, precio_compra=?, precio_venta=?, stock=?, proveedor=?, categoria=? WHERE id=?",
                                           (inv_codigo, inv_nombre, c_val, v_val, s_val, inv_prov.upper(), inv_cat.upper(), producto_existente[0]))
                            mensaje_guardado = "¡Producto existente actualizado exitosamente!"
                        else:
                            cur_db.execute("INSERT INTO productos (codigo, nombre, precio_compra, precio_venta, stock, proveedor, categoria) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                           (inv_codigo, inv_nombre, c_val, v_val, s_val, inv_prov.upper(), inv_cat.upper()))
                            mensaje_guardado = "¡Producto guardado exitosamente!"
                    conn_db.commit()
                    st.success(mensaje_guardado)
                    st.session_state.pop("inv_producto_id", None)
                    st.session_state.pop("inv_ficha_abierta", None)
                    st.rerun()
                except Exception as ex: st.error(f"Error: {ex}")
            else: st.error("El nombre es obligatorio.")

        if btn_actualizar_inv:
            if inv_codigo or inv_nombre:
                try:
                    c_val = int(float(inv_compra)) if inv_compra else 0
                    v_val = int(float(inv_venta)) if inv_venta else 0
                    s_val = int(inv_stock) if inv_stock else 0
                    producto_id_edicion = st.session_state.get("inv_producto_id")
                    if producto_id_edicion:
                        cur_db.execute("UPDATE productos SET codigo=?, nombre=?, precio_compra=?, precio_venta=?, stock=?, proveedor=?, categoria=? WHERE id=?",
                                       (inv_codigo, inv_nombre, c_val, v_val, s_val, inv_prov.upper(), inv_cat.upper(), producto_id_edicion))
                    else:
                        cur_db.execute("UPDATE productos SET precio_compra=?, precio_venta=?, stock=?, proveedor=?, categoria=?, nombre=? WHERE codigo=? OR nombre=?",
                                       (c_val, v_val, s_val, inv_prov.upper(), inv_cat.upper(), inv_nombre, inv_codigo, inv_nombre))
                    conn_db.commit()
                    st.success("¡Actualizado correctamente!")
                    st.session_state.pop("inv_producto_id", None)
                    st.session_state.pop("inv_ficha_abierta", None)
                    st.rerun()
                except Exception as ex: st.error(f"Error: {ex}")
            else: st.error("Ingrese código o nombre.")

        cur_db.execute("SELECT precio_compra, precio_venta, stock FROM productos")
        todos_p = cur_db.fetchall()
        total_invertido = sum((p[0] or 0) * (p[2] or 0) for p in todos_p)
        total_valor_venta = sum((p[1] or 0) * (p[2] or 0) for p in todos_p)
        conn_db.close()

        st.markdown(f"""
            <div style="background-color: #161b22; padding: 10px; border-radius: 6px; margin-top: 10px;">
                <div style="color: #ffcc00; font-weight: bold; font-size: 10px;">Invertido: ${total_invertido:,.2f}</div>
                <div style="color: #00ffcc; font-weight: bold; font-size: 10px; margin-top: 4px;">VALOR TOTAL : ${total_valor_venta:,.2f}</div>
            </div>
        """, unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with col_inv_der:
        st.markdown('<div class="jd-card">', unsafe_allow_html=True)
        conn = obtener_conexion()
        query_inv = "SELECT id as ID, codigo as Código, nombre as Nombre, precio_compra as 'Precio Compra', precio_venta as 'Precio Venta', stock as Stock, proveedor as Proveedor, categoria as Categoría FROM productos"
        if inv_busqueda:
            query_inv += f" WHERE nombre LIKE '%{inv_busqueda}%' OR codigo LIKE '%{inv_busqueda}%'"
        query_inv += " ORDER BY categoria ASC, nombre ASC"
        df_inventario_tabla = consultar_dataframe(conn, query_inv)
        conn.close()

        if not df_inventario_tabla.empty:
            df_inventario_tabla['Precio Compra'] = df_inventario_tabla['Precio Compra'].apply(lambda x: f"{int(x):,}" if pd.notna(x) else "0")
            df_inventario_tabla['Precio Venta'] = df_inventario_tabla['Precio Venta'].apply(lambda x: f"{int(x):,}" if pd.notna(x) else "0")

        def resaltar_stock_bajo(row):
            try:
                if int(str(row['Stock']).replace(',', '')) <= 1:
                    return ['background-color: #7f1d1d; color: white; font-weight: bold;'] * len(row)
            except: pass
            return [''] * len(row)

        if df_inventario_tabla.empty:
            st.info("No hay productos para mostrar.")
        else:
            st.markdown(
                "<div style='display:grid;grid-template-columns:1.1fr 2.2fr 1.1fr 1.1fr .7fr 1.4fr 1.2fr 1fr;gap:6px;padding:8px;background:#1f2937;color:#facc15;font-weight:700;font-size:12px;'>"
                "<span>Código</span><span>Nombre</span><span>Compra</span><span>Venta</span><span>Stock</span><span>Proveedor</span><span>Categoría</span><span>Ficha</span></div>",
                unsafe_allow_html=True,
            )
            with st.container(height=600):
                for _, fila_inv in df_inventario_tabla.iterrows():
                    inv_id_fila = int(fila_inv["ID"])
                    stock_fila = int(fila_inv["Stock"] or 0)
                    color_stock = "#7f1d1d" if stock_fila <= 1 else "#111827"
                    row_inv = st.columns([1.1, 2.2, 1.1, 1.1, .7, 1.4, 1.2, 1])
                    with row_inv[0]: st.caption(str(fila_inv["Código"] or ""))
                    with row_inv[1]: st.markdown(f"<span style='font-size:12px;color:#f8fafc'>{fila_inv['Nombre']}</span>", unsafe_allow_html=True)
                    with row_inv[2]: st.caption(f"${float(str(fila_inv['Precio Compra'] or 0).replace(',', '')):,.0f}")
                    with row_inv[3]: st.caption(f"${float(str(fila_inv['Precio Venta'] or 0).replace(',', '')):,.0f}")
                    with row_inv[4]: st.markdown(f"<span style='background:{color_stock};padding:2px 5px;border-radius:4px;color:white;font-weight:700'>{stock_fila}</span>", unsafe_allow_html=True)
                    with row_inv[5]: st.caption(str(fila_inv["Proveedor"] or ""))
                    with row_inv[6]: st.caption(str(fila_inv["Categoría"] or ""))
                    with row_inv[7]:
                        if st.button("📄 Ver ficha", key=f"inv_ficha_tabla_{inv_id_fila}", help="Ver ficha completa del producto"):
                            mostrar_ficha_producto(inv_id_fila)
                    st.markdown("<hr style='margin:2px 0 4px;border-color:#334155'>", unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

# =========================================================
# ➕ PESTAÑA: CREAR ORDEN DE SERVICIO (AUTORRELLENO BLINDADO CON STATE)
# =========================================================
if cfg['modo_taller'] == 1:
    if st.session_state.modulo_principal_activo == "crear_orden":
        if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
            col_tlg1, col_tlg2, col_tlg3 = st.columns([2, 1, 2])
            with col_tlg2:
                st.image(cfg['logo_path'], width=120)

        st.markdown('<div class="jd-card">', unsafe_allow_html=True)
        st.subheader("➕ Registrar Nueva Orden de Servicio")
        
        # Cargar base de datos de clientes previos desde SQLite
        conn_cli = obtener_conexion()
        cur_cli = conn_cli.cursor()
        try:
            cur_cli.execute("SELECT DISTINCT cliente, cedula, telefono, direccion FROM ordenes_servicio WHERE cliente IS NOT NULL AND cliente != '' ORDER BY id DESC")
            clientes_registrados = cur_cli.fetchall()
        except:
            clientes_registrados = []
        conn_cli.close()

        # Lienzo interactivo real para patrón
        def renderizar_lienzo_patron(secuencia_actual):
            secuencia_inicial = "".join(
                c for c in str(secuencia_actual or "") if c in "123456789"
            )
            secuencia = pattern_drawer_component(
                sequence=secuencia_inicial,
                reset_token=st.session_state.get("patron_reset_token", 0),
                key=f"pattern_drawer_{st.session_state.form_counter}_{st.session_state.get('patron_reset_token', 0)}"
            )
            if secuencia is None:
                secuencia = secuencia_inicial
            secuencia = "".join(c for c in str(secuencia) if c in "123456789")
            st.session_state.patron_secuencia = secuencia
            st.caption(f"Secuencia actual: {secuencia or '—'}")
            return secuencia

        # Pad de firma automático
        def renderizar_pad_firma(secuencia_actual):
            sec_inicial = str(secuencia_actual or "")
            secuencia = signature_pad_component(
                sequence=sec_inicial,
                key=f"signature_pad_{st.session_state.form_counter}"
            )
            if secuencia is None:
                secuencia = sec_inicial
            st.session_state.firma_secuencia = secuencia
            return secuencia

        fc = st.session_state.form_counter

        # --- SELECTOR CON CARGA DIRECTA VÍA SESSION_STATE ---
        if clientes_registrados:
            st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
            st.markdown("<div class='lbl-celeste'>🔍 Seleccionar Cliente Frecuente:</div>", unsafe_allow_html=True)
            
            opciones_clientes = ["-- Seleccionar cliente existente --"] + [f"{c[0]} — CC: {c[1]} — Tel: {c[2]}" for c in clientes_registrados]
            
            sel_col1, sel_col2 = st.columns([3, 1])
            with sel_col1:
                cliente_seleccionado_dropdown = st.selectbox(
                    "Seleccionar cliente",
                    options=opciones_clientes,
                    key=f"select_cli_directo_{fc}",
                    label_visibility="collapsed"
                )
            with sel_col2:
                btn_cargar_datos_cli = st.button("📥 Cargar Datos", key=f"btn_cargar_datos_{fc}", use_container_width=True)

            if btn_cargar_datos_cli:
                if cliente_seleccionado_dropdown != "-- Seleccionar cliente existente --":
                    for c in clientes_registrados:
                        txt_comparacion = f"{c[0]} — CC: {c[1]} — Tel: {c[2]}"
                        if txt_comparacion == cliente_seleccionado_dropdown:
                            # Actualizar las claves reales de los widgets. Cambiar
                            # solo val_* no actualizaba de forma fiable los campos
                            # visibles después del rerun.
                            datos_cli = {
                                "ced": str(c[1]) if c[1] else "",
                                "nom": str(c[0]) if c[0] else "",
                                "tel": str(c[2]) if c[2] else "",
                                "dir": str(c[3]) if c[3] else ""
                            }
                            st.session_state.val_ced = datos_cli["ced"]
                            st.session_state.val_nom = datos_cli["nom"]
                            st.session_state.val_tel = datos_cli["tel"]
                            st.session_state.val_dir = datos_cli["dir"]
                            st.session_state[f"t_ced_{fc}"] = datos_cli["ced"]
                            st.session_state[f"t_cli_{fc}"] = datos_cli["nom"]
                            st.session_state[f"t_tel_{fc}"] = datos_cli["tel"]
                            st.session_state[f"t_dir_{fc}"] = datos_cli["dir"]
                            break
                    st.success("¡Datos del cliente cargados con éxito!")
                    st.rerun()
                else:
                    st.warning("Por favor, seleccione un cliente válido de la lista.")

            st.markdown('</div>', unsafe_allow_html=True)

        col_b1, col_b2, col_b3 = st.columns([1, 1, 1])
        
        with col_b1:
            st.markdown('<div class="lbl-amarillo">DATOS DEL CLIENTE</div>', unsafe_allow_html=True)
            ot_cedula = st.text_input("Cédula / NIT", value=st.session_state.val_ced, placeholder="* Cédula / NIT / ID", key=f"t_ced_{fc}")
            ot_cliente = st.text_input("Nombre del cliente *", value=st.session_state.val_nom, placeholder="* Nombre del cliente", key=f"t_cli_{fc}")
            ot_tel = st.text_input("Teléfono *", value=st.session_state.val_tel, placeholder="* Teléfono", key=f"t_tel_{fc}")
            ot_dir = st.text_input("Dirección", value=st.session_state.val_dir, placeholder="Dirección", key=f"t_dir_{fc}")

        with col_b2:
            st.markdown('<div class="lbl-amarillo">DATOS DEL SERVICIO Y EQUIPO</div>', unsafe_allow_html=True)
            ot_falla = st.text_area("Falla reportada *", placeholder="* Escriba la falla o descripción detallada...", height=68, key=f"t_fa_{fc}")

            tipos_dispositivo = [
                "Celular",
                "Computador",
                "Tablet",
                "Consola de videojuegos",
                "Otro dispositivo",
            ]
            tipo_dispositivo = st.selectbox(
                "Tipo de dispositivo *",
                options=tipos_dispositivo,
                key=f"tipo_dispositivo_{fc}",
                help="Selecciona el tipo para mostrar las marcas y modelos correspondientes.",
            )
            colores_tipos = {
                "Celular": ("#0ea5e9", "#d8f4ff"),
                "Computador": ("#8b5cf6", "#eadfff"),
                "Tablet": ("#14b8a6", "#d3faf4"),
                "Consola de videojuegos": ("#f97316", "#ffe2cc"),
                "Otro dispositivo": ("#64748b", "#e2e8f0"),
            }
            color_tipo, fondo_tipo = colores_tipos.get(tipo_dispositivo, ("#64748b", "#e2e8f0"))
            st.markdown(
                f"""<style>
                .st-key-tipo_dispositivo_{fc} {{
                    background: {fondo_tipo} !important;
                    border: 2px solid {color_tipo} !important;
                    border-radius: 18px !important;
                    padding: 8px 12px 4px !important;
                    box-shadow: 0 0 12px {color_tipo}66 !important;
                }}
                .st-key-tipo_dispositivo_{fc} label {{
                    color: #172033 !important;
                    -webkit-text-fill-color: #172033 !important;
                    font-weight: 900 !important;
                    text-shadow: 0 1px 0 rgba(255,255,255,.55) !important;
                }}
                .st-key-tipo_dispositivo_{fc} [data-baseweb="select"] > div {{
                    border: 2px solid {color_tipo} !important;
                    border-radius: 999px !important;
                    background: rgba(15, 23, 42, .92) !important;
                }}
                </style>""",
                unsafe_allow_html=True,
            )
            tipo_manual = ""
            if tipo_dispositivo == "Otro dispositivo":
                tipo_manual = st.text_input(
                    "Escriba el tipo de dispositivo",
                    placeholder="Ejemplo: reloj inteligente, cámara o dron",
                    key=f"tipo_manual_{fc}",
                ).strip()
            tipo_final = tipo_manual or tipo_dispositivo
            marca_key = f"marca_eq_{fc}"
            tipo_anterior_key = f"tipo_dispositivo_anterior_{fc}"
            if st.session_state.get(tipo_anterior_key) != tipo_dispositivo:
                st.session_state[tipo_anterior_key] = tipo_dispositivo
                st.session_state.pop(marca_key, None)
                st.session_state.pop(f"modelo_eq_{fc}", None)
                st.session_state[f"modelo_manual_activo_{fc}"] = False
                st.session_state.pop(f"modelo_manual_{fc}", None)

            marcas_equipo = [
                "Samsung", "Apple", "Xiaomi", "Motorola", "Huawei", "Oppo",
                "Tecno", "Infinix", "Honor", "Nokia", "Vivo", "Realme",
                "ZTE", "Alcatel", "Google Pixel", "OnePlus", "itel", "Otra marca / escribir manualmente",
            ]
            modelos_por_marca = {
"Samsung": ['Galaxy A01', 'Galaxy A01 Core', 'Galaxy A02', 'Galaxy A02s', 'Galaxy A03', 'Galaxy A03 Core', 'Galaxy A03s', 'Galaxy A04', 'Galaxy A04e', 'Galaxy A04s', 'Galaxy A05', 'Galaxy A05s', 'Galaxy A06', 'Galaxy A06 5G', 'Galaxy A07', 'Galaxy A07 5G', 'Galaxy A07s', 'Galaxy A08', 'Galaxy A10', 'Galaxy A10e', 'Galaxy A10s', 'Galaxy A11', 'Galaxy A12', 'Galaxy A12 Nacho', 'Galaxy A13', 'Galaxy A13 5G', 'Galaxy A14', 'Galaxy A14 5G', 'Galaxy A15', 'Galaxy A15 5G', 'Galaxy A16', 'Galaxy A16 5G', 'Galaxy A17', 'Galaxy A17 5G', 'Galaxy A18', 'Galaxy A20', 'Galaxy A20e', 'Galaxy A20s', 'Galaxy A21', 'Galaxy A21s', 'Galaxy A22', 'Galaxy A22 5G', 'Galaxy A23', 'Galaxy A23 5G', 'Galaxy A24', 'Galaxy A25 5G', 'Galaxy A26 5G', 'Galaxy A27 5G', 'Galaxy A3', 'Galaxy A3 (2016)', 'Galaxy A3 (2017)', 'Galaxy A30', 'Galaxy A30s', 'Galaxy A31', 'Galaxy A32', 'Galaxy A32 5G', 'Galaxy A33 5G', 'Galaxy A34 5G', 'Galaxy A35 5G', 'Galaxy A36 5G', 'Galaxy A37 5G', 'Galaxy A40', 'Galaxy A41', 'Galaxy A42 5G', 'Galaxy A5', 'Galaxy A5 (2016)', 'Galaxy A5 (2017)', 'Galaxy A50', 'Galaxy A50s', 'Galaxy A51', 'Galaxy A51 5G', 'Galaxy A51 5G UW', 'Galaxy A52', 'Galaxy A52 5G', 'Galaxy A52s 5G', 'Galaxy A53 5G', 'Galaxy A54 5G', 'Galaxy A55 5G', 'Galaxy A56 5G', 'Galaxy A57 5G', 'Galaxy A6', 'Galaxy A6+', 'Galaxy A60', 'Galaxy A6s', 'Galaxy A7', 'Galaxy A7 (2016)', 'Galaxy A7 (2017)', 'Galaxy A7 (2018)', 'Galaxy A70', 'Galaxy A70s', 'Galaxy A71', 'Galaxy A71 5G', 'Galaxy A71 5G UW', 'Galaxy A72', 'Galaxy A73 5G', 'Galaxy A8', 'Galaxy A8 (2016)', 'Galaxy A8 (2018)', 'Galaxy A8+ (2018)', 'Galaxy A8 Star', 'Galaxy A8s', 'Galaxy A80', 'Galaxy A82 5G', 'Galaxy A9', 'Galaxy A9 (2016)', 'Galaxy A9 Pro (2016)', 'Galaxy A9 (2018)', 'Galaxy A90 5G', 'Galaxy S24', 'Galaxy S24+', 'Galaxy S24 Ultra', 'Galaxy S24 FE', 'Galaxy S25', 'Galaxy S25+', 'Galaxy S25 Ultra', 'Galaxy S25 Edge', 'Galaxy S25 FE', 'Galaxy S26', 'Galaxy S26+', 'Galaxy S26 Ultra', 'Galaxy S26 FE', 'Galaxy Note 10', 'Galaxy Note 10+', 'Galaxy Note 20', 'Galaxy Note 20 Ultra', 'Galaxy Z Flip5', 'Galaxy Z Flip6', 'Galaxy Z Flip7', 'Galaxy Z Flip8', 'Galaxy Z Fold5', 'Galaxy Z Fold6', 'Galaxy Z Fold7', 'Galaxy Z Fold8', 'Galaxy Z Fold8 Ultra', 'Otro modelo / escribir manualmente'],
                "Apple": ["iPhone 8", "iPhone X", "iPhone XR", "iPhone XS", "iPhone 11", "iPhone 11 Pro", "iPhone 11 Pro Max", "iPhone SE 2020", "iPhone 12", "iPhone 12 mini", "iPhone 12 Pro", "iPhone 12 Pro Max", "iPhone 13", "iPhone 13 mini", "iPhone 13 Pro", "iPhone 13 Pro Max", "iPhone SE 2022", "iPhone 14", "iPhone 14 Plus", "iPhone 14 Pro", "iPhone 14 Pro Max", "iPhone 15", "iPhone 15 Plus", "iPhone 15 Pro", "iPhone 15 Pro Max", "iPhone 16", "iPhone 16 Plus", "iPhone 16 Pro", "iPhone 16 Pro Max", "iPhone 16e", "iPhone 17", "iPhone 17e", "iPhone 17 Pro", "iPhone 17 Pro Max", "iPhone Air", "iPhone 18", "iPhone 18 Pro", "iPhone 18 Pro Max", "iPhone 18e", "Otro modelo / escribir manualmente"],
"Xiaomi": ['Redmi Note 8', 'Redmi Note 8T', 'Redmi Note 8 Pro', 'Redmi Note 8 (2021)', 'Redmi Note 9', 'Redmi Note 9S', 'Redmi Note 9 Pro', 'Redmi Note 9 Pro Max', 'Redmi Note 9 4G', 'Redmi Note 9 5G', 'Redmi Note 9 Pro 5G', 'Redmi Note 9T', 'Redmi Note 10', 'Redmi Note 10S', 'Redmi Note 10 5G', 'Redmi Note 10 Pro', 'Redmi Note 10 Pro Max', 'Redmi Note 10 Pro 5G', 'Redmi Note 10T 5G', 'Redmi Note 10 JE', 'Redmi Note 10 Lite', 'Redmi Note 11', 'Redmi Note 11S', 'Redmi Note 11S 5G', 'Redmi Note 11 Pro', 'Redmi Note 11 Pro 5G', 'Redmi Note 11 Pro+ 5G', 'Redmi Note 11E', 'Redmi Note 11E Pro', 'Redmi Note 11T 5G', 'Redmi Note 11T Pro', 'Redmi Note 11T Pro+', 'Redmi Note 11 SE', 'Redmi Note 11R', 'Redmi Note 11 (2022)', 'Redmi Note 12', 'Redmi Note 12 5G', 'Redmi Note 12S', 'Redmi Note 12 Pro', 'Redmi Note 12 Pro 5G', 'Redmi Note 12 Pro+ 5G', 'Redmi Note 12 Discovery Edition', 'Redmi Note 12 Turbo', 'Redmi Note 12T Pro', 'Redmi Note 12R', 'Redmi Note 12R Pro', 'Redmi Note 13', 'Redmi Note 13 5G', 'Redmi Note 13 Pro', 'Redmi Note 13 Pro 5G', 'Redmi Note 13 Pro+ 5G', 'Redmi Note 13R', 'Redmi Note 13R Pro', 'Redmi Note 14', 'Redmi Note 14 5G', 'Redmi Note 14S', 'Redmi Note 14 Pro', 'Redmi Note 14 Pro 5G', 'Redmi Note 14 Pro+ 5G', 'Redmi Note 15', 'Redmi Note 15 5G', 'Redmi Note 15 Pro', 'Redmi Note 15 Pro 5G', 'Redmi Note 15 Pro+ 5G', 'Redmi Note 17', 'Redmi Note 17 5G', 'Redmi Note 17 Pro', 'Redmi Note 17 Pro 5G', 'Redmi Note 17 Pro Max 5G', 'Redmi 8', 'Redmi 8A', 'Redmi 8A Dual', 'Redmi 8A Pro', 'Redmi 9', 'Redmi 9A', 'Redmi 9AT', 'Redmi 9A Sport', 'Redmi 9C', 'Redmi 9C NFC', 'Redmi 9i', 'Redmi 9i Sport', 'Redmi 9 Prime', 'Redmi 9 Power', 'Redmi 9T', 'Redmi 9 Activ', 'Redmi 10', 'Redmi 10 Prime', 'Redmi 10 (2022)', 'Redmi 10 Prime 2022', 'Redmi 10 5G', 'Redmi 10A', 'Redmi 10A Sport', 'Redmi 10C', 'Redmi 10 Power', 'Redmi 11 Prime', 'Redmi 11 Prime 5G', 'Redmi 12', 'Redmi 12 5G', 'Redmi 12C', 'Redmi 13', 'Redmi 13 5G', 'Redmi 13C', 'Redmi 13C 5G', 'Redmi 13R 5G', 'Redmi 14C', 'Redmi 14C 5G', 'Redmi 14R 5G', 'Redmi 15', 'Redmi 15 5G', 'Redmi 15C', 'Redmi 15C 5G', 'Redmi 17', 'Redmi 17 5G', 'Redmi 17C 5G', 'Redmi A1', 'Redmi A1+', 'Redmi A2', 'Redmi A2+', 'Redmi A3', 'Redmi A3x', 'Redmi A3 Pro', 'Redmi A4 5G', 'Redmi A5', 'Redmi A7', 'Redmi A7 Pro', 'Redmi Turbo 3', 'Redmi Turbo 4', 'Redmi Turbo 4 Pro', 'Redmi Turbo 5', 'POCO F2 Pro', 'POCO F3', 'POCO F3 GT', 'POCO F4', 'POCO F4 GT', 'POCO F5', 'POCO F5 Pro', 'POCO F6', 'POCO F6 Pro', 'POCO F7', 'POCO F7 Pro', 'POCO F7 Ultra', 'POCO F8 Pro', 'POCO F8 Ultra', 'POCO F9 Pro', 'POCO F9 Ultra', 'POCO X2', 'POCO X3', 'POCO X3 NFC', 'POCO X3 Pro', 'POCO X3 GT', 'POCO X4 Pro 5G', 'POCO X4 GT', 'POCO X5 5G', 'POCO X5 Pro 5G', 'POCO X6', 'POCO X6 Neo', 'POCO X6 Pro', 'POCO X7', 'POCO X7 Pro', 'POCO X8', 'POCO X8s', 'POCO X8 Power', 'POCO X8 Pro', 'POCO X8 Pro Max', 'POCO M2', 'POCO M2 Pro', 'POCO M2 Reloaded', 'POCO M3', 'POCO M3 Pro 5G', 'POCO M4 Pro', 'POCO M4 Pro 5G', 'POCO M4 5G', 'POCO M5', 'POCO M5s', 'POCO M6', 'POCO M6 5G', 'POCO M6 Pro', 'POCO M6 Pro 5G', 'POCO M6 Plus 5G', 'POCO M7', 'POCO M7 5G', 'POCO M7 Pro 5G', 'POCO M7 Plus', 'POCO M8 5G', 'POCO M8s 5G', 'POCO M8 Power 5G', 'POCO M8 Pro 5G', 'POCO C3', 'POCO C31', 'POCO C40', 'POCO C50', 'POCO C51', 'POCO C55', 'POCO C61', 'POCO C65', 'POCO C71', 'POCO C75', 'POCO C75 5G', 'POCO C81', 'POCO C81 Pro', 'POCO C85', 'POCO C85 5G', 'POCO C95 Pro', 'Mi 9T', 'Mi 9T Pro', 'Mi Note 10', 'Mi Note 10 Pro', 'Mi Note 10 Lite', 'Mi 10', 'Mi 10 Pro', 'Mi 10 Ultra', 'Mi 10 Lite 5G', 'Mi 10 Youth 5G', 'Mi 10T', 'Mi 10T Pro', 'Mi 10T Lite', 'Mi 10i 5G', 'Mi 10S', 'Mi 11', 'Mi 11 Pro', 'Mi 11 Ultra', 'Mi 11 Lite', 'Mi 11 Lite 5G', 'Xiaomi 11 Lite 5G NE', 'Mi 11i', 'Xiaomi 11T', 'Xiaomi 11T Pro', 'Xiaomi 11i', 'Xiaomi 11i HyperCharge', 'Xiaomi 12', 'Xiaomi 12X', 'Xiaomi 12 Pro', 'Xiaomi 12S', 'Xiaomi 12S Pro', 'Xiaomi 12S Ultra', 'Xiaomi 12 Lite', 'Xiaomi 12T', 'Xiaomi 12T Pro', 'Xiaomi 13', 'Xiaomi 13 Pro', 'Xiaomi 13 Ultra', 'Xiaomi 13 Lite', 'Xiaomi 13T', 'Xiaomi 13T Pro', 'Xiaomi 14', 'Xiaomi 14 Pro', 'Xiaomi 14 Ultra', 'Xiaomi 14 Civi', 'Xiaomi 14T', 'Xiaomi 14T Pro', 'Xiaomi 15', 'Xiaomi 15 Pro', 'Xiaomi 15 Ultra', 'Xiaomi 15S Pro', 'Xiaomi 15T', 'Xiaomi 15T Pro', 'Xiaomi 17', 'Xiaomi 17 Pro', 'Xiaomi 17 Pro Max', 'Xiaomi 17 Ultra', 'Xiaomi 17T', 'Xiaomi 17T Pro', 'Xiaomi 18', 'Xiaomi 18 Pro', 'Xiaomi 18 Pro Max', 'Otro modelo / escribir manualmente'],
                "Motorola": ["Moto E13", "Moto E14", "Moto E20", "Moto E22", "Moto E32", "Moto E40", "Moto G10", "Moto G20", "Moto G22", "Moto G23", "Moto G24", "Moto G30", "Moto G31", "Moto G32", "Moto G41", "Moto G42", "Moto G52", "Moto G53", "Moto G54", "Moto G60", "Moto G62", "Moto G72", "Moto G73", "Moto G84", "Moto G85", "Moto G86", "Moto Edge 20", "Moto Edge 30", "Moto Edge 40", "Moto Edge 50", "Moto Edge 60", "Razr 40", "Razr 50", "Razr 60", "Otro modelo / escribir manualmente"],
                "Huawei": ["Y5", "Y6", "Y7", "Y8", "Y9", "Y9 Prime", "P Smart", "P20 Lite", "P30 Lite", "P40 Lite", "Nova 3i", "Nova 5T", "Nova 7i", "Mate 20 Lite", "Mate 30 Pro", "Otro modelo / escribir manualmente"],
                "Oppo": ['A11', 'A11s', 'A11x', 'A12', 'A12e', 'A12s', 'A15', 'A15s', 'A16', 'A16e', 'A16K', 'A16s', 'A17', 'A17k', 'A18', 'A18s', 'A1', 'A1 Pro', 'A1x', 'A2', 'A2m', 'A2 Pro', 'A2x', 'A3', 'A3 5G', 'A3 Pro', 'A3x', 'A3x 5G', 'A5', 'A5 5G', 'A5 Pro', 'A5 Pro 5G', 'A5x', 'A6', 'A6 Pro', 'A6x', 'A31', 'A32', 'A33', 'A35', 'A36', 'A38', 'A39', 'A40', 'A40m', 'A52', 'A53', 'A53 5G', 'A53s', 'A53s 5G', 'A54', 'A54 5G', 'A54s', 'A55', 'A55 5G', 'A55s', 'A55s 5G', 'A56 5G', 'A56s 5G', 'A57', 'A57 4G', 'A57 5G', 'A57e', 'A57s', 'A58', 'A58 5G', 'A58x', 'A59 5G', 'A60', 'A60 5G', 'A72', 'A72 5G', 'A73', 'A73 5G', 'A74', 'A74 5G', 'A76', 'A77', 'A77 4G', 'A77 5G', 'A77s', 'A78', 'A78 5G', 'A79 5G', 'A80 5G', 'A91', 'A92', 'A92s', 'A93', 'A93 5G', 'A93s 5G', 'A94', 'A94 5G', 'A95', 'A95 5G', 'A96', 'A96 5G', 'A97 5G', 'A98 5G', 'Reno3', 'Reno3 5G', 'Reno3 Pro', 'Reno3 Pro 5G', 'Reno3 Youth', 'Reno4', 'Reno4 5G', 'Reno4 Pro', 'Reno4 Pro 5G', 'Reno4 SE', 'Reno4 Z 5G', 'Reno4 F', 'Reno4 Lite', 'Reno5', 'Reno5 4G', 'Reno5 5G', 'Reno5 Pro 5G', 'Reno5 Pro+ 5G', 'Reno5 K', 'Reno5 Lite', 'Reno5 F', 'Reno5 Z', 'Reno5 A', 'Reno6', 'Reno6 5G', 'Reno6 Pro 5G', 'Reno6 Pro+ 5G', 'Reno6 Z', 'Reno6 Lite', 'Reno7', 'Reno7 5G', 'Reno7 Pro 5G', 'Reno7 SE 5G', 'Reno7 Z 5G', 'Reno7 Lite', 'Reno7 A', 'Reno8', 'Reno8 4G', 'Reno8 5G', 'Reno8 Pro', 'Reno8 Pro 5G', 'Reno8 Pro+', 'Reno8 Lite', 'Reno8 Z', 'Reno8 T', 'Reno8 T 5G', 'Reno9', 'Reno9 Pro', 'Reno9 Pro+', 'Reno9 A', 'Reno10', 'Reno10 5G', 'Reno10 Pro', 'Reno10 Pro 5G', 'Reno10 Pro+ 5G', 'Reno11', 'Reno11 5G', 'Reno11 Pro', 'Reno11 Pro 5G', 'Reno11 F 5G', 'Reno11 A', 'Reno12', 'Reno12 5G', 'Reno12 Pro', 'Reno12 Pro 5G', 'Reno12 F', 'Reno12 F 5G', 'Reno12 FS', 'Reno12 FS 5G', 'Reno13', 'Reno13 5G', 'Reno13 Pro', 'Reno13 Pro 5G', 'Reno13 F', 'Reno13 F 5G', 'Reno13 FS', 'Reno14', 'Reno14 5G', 'Reno14 Pro', 'Reno14 Pro 5G', 'Reno14 F', 'Reno15', 'Reno15 Pro', 'Reno15 Pro Max', 'Find X2', 'Find X2 Pro', 'Find X2 Neo', 'Find X2 Lite', 'Find X3', 'Find X3 Pro', 'Find X3 Neo', 'Find X3 Lite', 'Find X5', 'Find X5 Pro', 'Find X5 Lite', 'Find X6', 'Find X6 Pro', 'Find X7', 'Find X7 Ultra', 'Find X8', 'Find X8 Pro', 'Find X8 Ultra', 'Find X8s', 'Find X8s+', 'Find X9', 'Find X9 Pro', 'Find X9 Ultra', 'Find N', 'Find N2', 'Find N2 Flip', 'Find N3', 'Find N3 Flip', 'Find N5', 'F15', 'F17', 'F17 Pro', 'F19', 'F19 Pro', 'F19 Pro+ 5G', 'F19s', 'F21 Pro', 'F21 Pro 5G', 'F21s Pro', 'F21s Pro 5G', 'F23 5G', 'F25 Pro 5G', 'F27 5G', 'F27 Pro+ 5G', 'F29 5G', 'F29 Pro 5G', 'K5', 'K7 5G', 'K7x', 'K9 5G', 'K9 Pro 5G', 'K9s', 'K9x', 'K10', 'K10 5G', 'K10 Pro 5G', 'K10x', 'K11', 'K11x', 'K12', 'K12 Plus', 'K12x', 'K13', 'K13x', 'Otro modelo / escribir manualmente'],
                "Tecno": ['Spark 5', 'Spark 5 Air', 'Spark 5 Pro', 'Spark 6', 'Spark 6 Air', 'Spark 6 Go', 'Spark 7', 'Spark 7P', 'Spark 7 Pro', 'Spark 7T', 'Spark 8', 'Spark 8C', 'Spark 8P', 'Spark 8 Pro', 'Spark 8T', 'Spark 9', 'Spark 9 Pro', 'Spark 9T', 'Spark 10', 'Spark 10 5G', 'Spark 10C', 'Spark 10 Pro', 'Spark 20', 'Spark 20C', 'Spark 20 Pro', 'Spark 20 Pro+', 'Spark 20 Pro 5G', 'Spark Go (2020)', 'Spark Go (2021)', 'Spark Go (2022)', 'Spark Go (2023)', 'Spark Go (2024)', 'Spark Go 1', 'Spark Go 1s', 'Spark Go 2', 'Spark 30', 'Spark 30 5G', 'Spark 30C', 'Spark 30C 5G', 'Spark 30 Pro', 'Spark 40', 'Spark 40 5G', 'Spark 40C', 'Spark 40 Pro', 'Spark 40 Pro+', 'Spark Slim', 'Camon 15', 'Camon 15 Air', 'Camon 15 Premier', 'Camon 15 Pro', 'Camon 16', 'Camon 16 Premier', 'Camon 16 Pro', 'Camon 16 S', 'Camon 17', 'Camon 17P', 'Camon 17 Pro', 'Camon 18', 'Camon 18i', 'Camon 18P', 'Camon 18 Premier', 'Camon 18T', 'Camon 19', 'Camon 19 Neo', 'Camon 19 Pro', 'Camon 19 Pro 5G', 'Camon 19 Pro Mondrian Edition', 'Camon 20', 'Camon 20 Pro', 'Camon 20 Pro 5G', 'Camon 20 Premier 5G', 'Camon 20s Pro 5G', 'Camon 30', 'Camon 30 5G', 'Camon 30 Pro 5G', 'Camon 30 Premier 5G', 'Camon 30S', 'Camon 30S Pro', 'Camon 40', 'Camon 40 Pro', 'Camon 40 Pro 5G', 'Camon 40 Premier 5G', 'Camon 50', 'Camon 50 Pro', 'Camon 50 Pro 5G', 'Camon 50 Premier 5G', 'Pova', 'Pova 2', 'Pova 3', 'Pova 4', 'Pova 4 Pro', 'Pova 5', 'Pova 5 Pro 5G', 'Pova 5G', 'Pova Neo', 'Pova Neo 2', 'Pova Neo 3', 'Pova Neo 5G', 'Pova 6', 'Pova 6 Neo', 'Pova 6 Neo 5G', 'Pova 6 Pro 5G', 'Pova 7', 'Pova 7 5G', 'Pova 7 Pro 5G', 'Pova 7 Ultra 5G', 'Pova 8', 'Pova 8 Pro 5G', 'Pova Curve 5G', 'Pop 4', 'Pop 4 Air', 'Pop 4 Pro', 'Pop 5', 'Pop 5 Go', 'Pop 5 LTE', 'Pop 5P', 'Pop 5 Pro', 'Pop 5S', 'Pop 5X', 'Pop 6', 'Pop 6 Go', 'Pop 6 Pro', 'Pop 7', 'Pop 7 Pro', 'Pop 8', 'Pop 9', 'Pop 9 4G', 'Pop 9 5G', 'Pop 10', 'Pop 10C', 'Phantom X', 'Phantom X2', 'Phantom X2 Pro', 'Phantom V Fold', 'Phantom V Flip', 'Phantom V Fold2', 'Phantom V Flip2', 'Phantom V Fold3', 'Phantom V Flip3', 'Pouvoir 4', 'Pouvoir 4 Pro', 'Otro modelo / escribir manualmente'],
                "Infinix": ['Hot 9', 'Hot 9 Play', 'Hot 9 Pro', 'Hot 10', 'Hot 10 Lite', 'Hot 10 Play', 'Hot 10T', 'Hot 10i', 'Hot 10S', 'Hot 10S NFC', 'Hot 11', 'Hot 11 (2022)', 'Hot 11 Play', 'Hot 11S', 'Hot 11S NFC', 'Hot 12', 'Hot 12 Play', 'Hot 12 Play NFC', 'Hot 12 Pro', 'Hot 12i', 'Hot 20', 'Hot 20 5G', 'Hot 20 Play', 'Hot 20S', 'Hot 20i', 'Hot 30', 'Hot 30 5G', 'Hot 30 Play', 'Hot 30 Play NFC', 'Hot 30i', 'Hot 40', 'Hot 40 Pro', 'Hot 40i', 'Hot 50', 'Hot 50 5G', 'Hot 50 Pro', 'Hot 50 Pro+', 'Hot 50i', 'Hot 60', 'Hot 60 5G', 'Hot 60 Pro', 'Hot 60 Pro+', 'Hot 60i', 'Hot 70', 'Hot 70 Pro', 'Hot 70 Pro+', 'Hot 70i', 'Note 7', 'Note 7 Lite', 'Note 8', 'Note 8i', 'Note 10', 'Note 10 Pro', 'Note 10 Pro NFC', 'Note 11', 'Note 11 Pro', 'Note 11S', 'Note 11i', 'Note 12', 'Note 12 (2023)', 'Note 12 5G', 'Note 12 G96', 'Note 12 Pro', 'Note 12 Pro 5G', 'Note 12 VIP', 'Note 12i', 'Note 12i (2022)', 'Note 30', 'Note 30 5G', 'Note 30 Pro', 'Note 30 VIP', 'Note 30i', 'Note 40', 'Note 40 5G', 'Note 40 Pro', 'Note 40 Pro 5G', 'Note 40 Pro+ 5G', 'Note 40S', 'Note 40X 5G', 'Note 50', 'Note 50 5G', 'Note 50 Pro', 'Note 50 Pro+ 5G', 'Note 50s 5G+', 'Note 50x 5G+', 'Note 60', 'Note 60 Pro', 'Note 60 Pro+', 'Smart 4', 'Smart 4 Plus', 'Smart 5', 'Smart 5 Pro', 'Smart 6', 'Smart 6 HD', 'Smart 6 Plus', 'Smart 7', 'Smart 7 HD', 'Smart 7 Plus', 'Smart 8', 'Smart 8 HD', 'Smart 8 Plus', 'Smart 8 Pro', 'Smart 9', 'Smart 9 HD', 'Smart 10', 'Smart 10 HD', 'Smart 10 Plus', 'Smart 11', 'Zero 8', 'Zero 8i', 'Zero X', 'Zero X Neo', 'Zero X Pro', 'Zero 5G', 'Zero 5G (2023)', 'Zero 20', 'Zero Ultra', 'Zero 30', 'Zero 30 5G', 'Zero 40', 'Zero 40 5G', 'Zero Flip', 'Zero Flip 2', 'GT 10 Pro', 'GT 20 Pro', 'GT 30 Pro', 'GT 40 Pro', 'S5 Pro', 'Otro modelo / escribir manualmente'],
                "Honor": ['X5b', 'X5b Plus', 'X5c', 'X5c Plus', 'X5d', 'X6a', 'X6b', 'X6b Plus', 'X6c', 'X6d 5G', 'X6e', 'X7a', 'X7b', 'X7c', 'X7d', 'X7d 5G', 'X7e', 'X7e Plus 5G', 'X8a', 'X8b', 'X8c', 'X8d', 'X8e s', 'X9a', 'X9b', 'X9c', 'X9c Smart', 'X9d', 'X60', 'X60 Pro', 'X60i', 'X60 GT', 'X70', 'X70i', '200', '200 Pro', '200 Lite', '200 Smart', '300', '300 Pro', '300 Ultra', '400', '400 Pro', '400 Lite', '400 Smart 5G', '500', '500 Pro', '600', '600 Lite', '600 Smart', '600 Elite 5G', '600e', 'Magic5', 'Magic5 Pro', 'Magic5 Lite', 'Magic6', 'Magic6 Pro', 'Magic6 Lite', 'Magic6 RSR Porsche Design', 'Magic7', 'Magic7 Pro', 'Magic7 Lite', 'Magic7 RSR Porsche Design', 'Magic8', 'Magic8 Pro', 'Magic8 Lite', 'Magic8 Pro Air', 'Magic8 RSR Porsche Design', 'Magic V2', 'Magic V3', 'Magic V5', 'Magic V6', 'Magic V Flip', 'Magic V Flip2', 'Play 10', 'Play 10A', 'Play 10C', 'Play 20A', 'Play 20C', 'Play 60', 'Play 60A', 'Power', 'Power2', 'GT Pro', 'Win', 'Win RT', 'Otro modelo / escribir manualmente'],
                "Nokia": ["C10", "C20", "C21", "C22", "C30", "C32", "G10", "G11", "G20", "G21", "G22", "G42", "G50", "G60", "2.4", "3.4", "5.4", "6.1", "7.2", "Otro modelo / escribir manualmente"],
                "Vivo": ['Y03', 'Y03T', 'Y04', 'Y04 4G', 'Y04s', 'Y05', 'Y05e', 'Y05s', 'Y11d', 'Y17s', 'Y18', 'Y18 5G', 'Y18e', 'Y18i', 'Y19', 'Y19 4G', 'Y19 5G', 'Y19e', 'Y19s', 'Y19s Pro', 'Y21 5G', 'Y21d', 'Y27', 'Y27 4G', 'Y27 5G', 'Y27s', 'Y28', 'Y28 4G', 'Y28 5G', 'Y28s', 'Y29', 'Y29 4G', 'Y29 5G', 'Y29s 5G', 'Y31 5G', 'Y31d', 'Y31s', 'Y31s 5G', 'Y36', 'Y36 4G', 'Y36 5G', 'Y37', 'Y37 Pro', 'Y38', 'Y38 5G', 'Y39', 'Y39 5G', 'Y100', 'Y100 4G', 'Y100 5G', 'Y100A', 'Y100i', 'Y100T', 'Y200', 'Y200 4G', 'Y200 5G', 'Y200e', 'Y200 GT', 'Y200i', 'Y200 Plus', 'Y200T', 'Y300 5G', 'Y300 Plus', 'Y300C', 'Y300i', 'Y300 Pro', 'Y300 Pro Plus', 'Y300T', 'Y400 4G', 'Y400 5G', 'Y400 Pro', 'Y500', 'V30', 'V30 Lite', 'V30 SE', 'V30 Pro', 'V40', 'V40 5G', 'V40 Lite', 'V40 Lite 4G', 'V40 Lite 5G', 'V40 SE', 'V40 SE 5G', 'V40 SE 80W', 'V40e', 'V40 Pro', 'V50', 'V50 5G', 'V50 Lite', 'V50 Lite 4G', 'V50 Lite 5G', 'V50e', 'V60', 'V60 Lite', 'V60 Lite 4G', 'V60 Lite 5G', 'V60e', 'V70', 'V70 FE', 'V80 Lite 5G', 'X100', 'X100 Pro', 'X100 Ultra', 'X100s', 'X100s Pro', 'X200', 'X200 Pro', 'X200 Pro mini', 'X200 Ultra', 'X200 FE', 'X200s', 'X300', 'X300 Pro', 'X300 FE', 'X500 Pro Max', 'X Fold2', 'X Fold3 Pro', 'X Fold5', 'X Flip', 'Otro modelo / escribir manualmente'],
                "Realme": ['12', '12 4G', '12 5G', '12+ 5G', '12 Lite', '12 Pro', '12 Pro+ 5G', '12x', '13', '13 4G', '13+', '13 Pro', '13 Pro+', '14', '14 5G', '14T', '14 Pro', '14 Pro 5G', '14 Pro+', '14x', '15', '15 5G', '15T', '15 Lite', '15 Pro', '15 Pro 5G', '15x', '16', '16 5G', '16T 5G', '16 Pro', '16 Pro 5G', '16 Pro 5G Harry Potter Edition', '16 Pro+', '16 Pro+ 5G', '16x', '16x 5G', 'GT 6', 'GT 6T', 'GT Neo6', 'GT Neo6 SE', 'GT 7', 'GT 7 5G', 'GT 7T', 'GT 7T 5G', 'GT 7 Pro', 'GT 7 Pro Racing', 'GT 8', 'GT 8 Pro', 'C61', 'C63', 'C63 5G', 'C65', 'C65 4G', 'C65 5G', 'C67', 'C67 4G', 'C71', 'C73', 'C75', 'C75 4G', 'C75 5G', 'C75x', 'C83', 'C83 5G', 'C85', 'C85 5G', 'C100', 'C100 4G', 'C100 5G', 'C100i', 'C100i 4G', 'C100x', 'Note 50', 'Note 60', 'Note 60x', 'Note 70', 'Note 80', 'P1', 'P1 Pro', 'P1 Speed', 'P2 Pro', 'P3', 'P3 Pro', 'P3 Ultra', 'P3 Lite', 'P3 Lite 4G', 'P3x', 'P4', 'P4 5G', 'P4 Power', 'P4 Power 5G', 'P4 Pro', 'P4 Pro 5G', 'P4R', 'P4R 5G', 'P4 Lite', 'P4 Lite 5G', 'P4s 5G', 'P4s Lite', 'P4x', 'P4x 4G', 'Narzo 70', 'Narzo 70 Pro', 'Narzo 70 Turbo', 'Narzo 70x', 'Narzo 80', 'Narzo 80 Lite', 'Narzo 80 Lite 5G', 'Narzo 80 Pro', 'Narzo 80x', 'Narzo 90', 'Narzo 90x 5G', 'Narzo 100 Lite', 'Narzo 100 Lite 5G', 'Narzo 100x', 'Narzo 100x 5G', 'Narzo Power', 'Narzo Power 5G', 'Narzo N61', 'Narzo N63', 'Narzo N65', 'Otro modelo / escribir manualmente'],
                "ZTE": ['Blade A31', 'Blade A31 Plus', 'Blade A33s', 'Blade A33 Plus', 'Blade A34', 'Blade A35', 'Blade A35e', 'Blade A36', 'Blade A51', 'Blade A52', 'Blade A52 Lite', 'Blade A53', 'Blade A53 Pro', 'Blade A54', 'Blade A55', 'Blade A56', 'Blade A71', 'Blade A72', 'Blade A72 5G', 'Blade A72s', 'Blade A73', 'Blade A73 5G', 'Blade A75', 'Blade A75 5G', 'Blade A76', 'Blade V30', 'Blade V30 Vita', 'Blade V40', 'Blade V40 Design', 'Blade V40 Pro', 'Blade V40 Smart', 'Blade V40 Vita', 'Blade V40s', 'Blade V41 Vita 5G', 'Blade V50', 'Blade V50 Design', 'Blade V50 Design 5G', 'Blade V50 Smart', 'Blade V50 Vita', 'Blade V60', 'Blade V60 Design', 'Blade V60 Smart', 'Blade V60 Vita', 'Blade V70', 'Blade V70 Design', 'Blade V70 Max', 'Blade V70 Vita', 'nubia Focus', 'nubia Focus 5G', 'nubia Focus Pro 5G', 'nubia Focus 2', 'nubia Focus 2 5G', 'nubia Focus 2 Ultra 5G', 'nubia Music', 'nubia Music 2', 'nubia Neo 5G', 'nubia Neo 2 5G', 'nubia Neo 3 4G', 'nubia Neo 3 5G', 'nubia Neo 3 GT 5G', 'nubia Flip 5G', 'nubia Flip 2 5G', 'nubia Z50', 'nubia Z50 Ultra', 'nubia Z50S Pro', 'nubia Z60 Ultra', 'nubia Z60 Ultra Leading Version', 'nubia Z60S Pro', 'nubia Z70 Ultra', 'nubia Z70S Ultra', 'nubia RedMagic 8 Pro', 'nubia RedMagic 8 Pro+', 'nubia RedMagic 8S Pro', 'nubia RedMagic 8S Pro+', 'nubia RedMagic 9 Pro', 'nubia RedMagic 9 Pro+', 'nubia RedMagic 9S Pro', 'nubia RedMagic 9S Pro+', 'nubia RedMagic 10 Pro', 'nubia RedMagic 10 Pro+', 'nubia RedMagic 10 Air', 'nubia RedMagic 10S Pro', 'nubia RedMagic 10S Pro+', 'Axon 40 Pro', 'Axon 40 Ultra', 'Axon 50 Ultra', 'Axon 60', 'Axon 60 Lite', 'Axon 60 Ultra', 'Otro modelo / escribir manualmente'],
                "Alcatel": ["1", "1L", "1S", "1V", "1B", "3L", "3X", "1SE", "5024", "5044", "Otro modelo / escribir manualmente"],
                "Google Pixel": ['6', '6 Pro', '6a', '7', '7 Pro', '7a', 'Fold', '8', '8 Pro', '8a', '9', '9 Pro', '9 Pro XL', '9 Pro Fold', '9a', '10', '10 Pro', '10 Pro XL', '10 Pro Fold', '10a', '11', '11 Pro', '11 Pro XL', '11 Pro Fold', 'Otro modelo / escribir manualmente'],
                "OnePlus": ['9', '9 Pro', '9R', '9RT 5G', '10 Pro', '10R', '10T', '11', '11R', '12', '12R', '13', '13R', '13T', '13s', '15', '15R', 'Open', 'Nord 2 5G', 'Nord 2T', 'Nord 3', 'Nord 4', 'Nord 5', 'Nord CE 5G', 'Nord CE 2 5G', 'Nord CE 2 Lite 5G', 'Nord CE 3', 'Nord CE 3 Lite', 'Nord CE4', 'Nord CE4 Lite', 'Nord CE5', 'Nord N20 5G', 'Nord N20 SE', 'Nord N30 5G', 'Nord N30 SE', 'Nord N300', 'Ace', 'Ace Pro', 'Ace Racing', 'Ace 2', 'Ace 2 Pro', 'Ace 2V', 'Ace 3', 'Ace 3 Pro', 'Ace 3V', 'Ace 5', 'Ace 5 Pro', 'Ace 5 Racing', 'Ace 5 Ultra', 'Otro modelo / escribir manualmente'],
                "itel": ['A04', 'A05s', 'A06', 'A23 Pro', 'A23s', 'A24 Pro', 'A25', 'A25 Pro', 'A26', 'A27', 'A33 Plus', 'A36', 'A37', 'A47', 'A48', 'A49', 'A49 Play', 'A50', 'A50C', 'A55', 'A56', 'A56 Pro', 'A58', 'A58 Lite', 'A58 Pro', 'A60', 'A60s', 'A70', 'A80', 'A90', 'A95 5G', 'P15', 'P17 Pro', 'P36', 'P36 Play', 'P36 Pro', 'P37', 'P37 Pro', 'P38', 'P38 Pro', 'P40', 'P40+', 'P55', 'P55 5G', 'P55+', 'P55T', 'P65', 'P65C', 'P70', 'S15', 'S15 Pro', 'S16', 'S16 Pro', 'S17', 'S18', 'S18 Pro', 'S23', 'S23+', 'S24', 'S25', 'S25 Ultra', 'RS4', 'City 100', 'City 200', 'Vision 1', 'Vision 1 Plus', 'Vision 1 Pro', 'Vision 2', 'Vision 2 Plus', 'Vision 2s', 'Vision 3', 'Vision 3 Plus', 'Vision 3 Turbo', 'Vision 5', 'Vision 5 Plus', 'Otro modelo / escribir manualmente'],
                "Otra marca / escribir manualmente": ["Escribir modelo manualmente"],
            }
            marcas_por_tipo = {
                "Celular": marcas_equipo,
                "Computador": [
                    "HP", "Lenovo", "Dell", "Asus", "Acer", "Apple", "Samsung",
                    "MSI", "Huawei", "Microsoft Surface", "Otra marca / escribir manualmente",
                ],
                "Tablet": [
                    "Samsung", "Apple", "Lenovo", "Huawei", "Xiaomi", "Amazon",
                    "Microsoft Surface", "TCL", "Otra marca / escribir manualmente",
                ],
                "Consola de videojuegos": [
                    "Sony PlayStation", "Microsoft Xbox", "Nintendo", "Valve Steam Deck",
                    "Asus ROG", "Lenovo Legion Go", "Otra marca / escribir manualmente",
                ],
                "Otro dispositivo": ["Otra marca / escribir manualmente"],
            }
            modelos_adicionales_por_tipo = {
                "Computador": {
                    "HP": ["Pavilion", "Envy", "Victus", "Omen", "EliteBook", "ProBook", "280 G", "Otro modelo / escribir manualmente"],
                    "Lenovo": ["IdeaPad 3", "IdeaPad 5", "ThinkPad E14", "ThinkPad T14", "Yoga Slim", "Legion 5", "Legion 7", "Otro modelo / escribir manualmente"],
                    "Dell": ["Inspiron 15", "Inspiron 14", "Vostro", "Latitude 3420", "Latitude 5420", "XPS 13", "G15", "Otro modelo / escribir manualmente"],
                    "Asus": ["VivoBook", "ZenBook", "ROG Strix", "TUF Gaming", "ExpertBook", "Chromebook", "Otro modelo / escribir manualmente"],
                    "Acer": ["Aspire 3", "Aspire 5", "Swift 3", "Nitro 5", "Predator Helios", "TravelMate", "Chromebook", "Otro modelo / escribir manualmente"],
                    "Apple": ["MacBook Air", "MacBook Pro", "iMac", "Mac mini", "Mac Studio", "Mac Pro", "Otro modelo / escribir manualmente"],
                    "Samsung": ["Galaxy Book", "Galaxy Book2", "Galaxy Book3", "Galaxy Book4", "Notebook", "Otro modelo / escribir manualmente"],
                    "MSI": ["Modern 14", "Katana", "Sword", "Cyborg", "Thin", "Raider", "Otro modelo / escribir manualmente"],
                    "Huawei": ["MateBook D", "MateBook 14", "MateBook X Pro", "MateBook E", "Otro modelo / escribir manualmente"],
                    "Microsoft Surface": ["Surface Laptop", "Surface Pro", "Surface Go", "Surface Book", "Surface Studio", "Otro modelo / escribir manualmente"],
                },
                "Tablet": {
                    "Samsung": ["Galaxy Tab A7", "Galaxy Tab A8", "Galaxy Tab A9", "Galaxy Tab S6 Lite", "Galaxy Tab S7", "Galaxy Tab S8", "Galaxy Tab S9", "Galaxy Tab S10", "Otro modelo / escribir manualmente"],
                    "Apple": ["iPad", "iPad Air", "iPad mini", "iPad Pro 11", "iPad Pro 12.9", "Otro modelo / escribir manualmente"],
                    "Lenovo": ["Tab M8", "Tab M9", "Tab M10", "Tab M11", "Tab P11", "Tab P12", "Yoga Tab", "Otro modelo / escribir manualmente"],
                    "Huawei": ["MatePad T8", "MatePad T10", "MatePad 10.4", "MatePad 11", "MatePad Pro", "Otro modelo / escribir manualmente"],
                    "Xiaomi": ["Redmi Pad", "Redmi Pad SE", "Xiaomi Pad 5", "Xiaomi Pad 6", "Xiaomi Pad 7", "Otro modelo / escribir manualmente"],
                    "Amazon": ["Fire 7", "Fire HD 8", "Fire HD 10", "Fire Max 11", "Otro modelo / escribir manualmente"],
                    "Microsoft Surface": ["Surface Go", "Surface Pro", "Otro modelo / escribir manualmente"],
                    "TCL": ["Tab 8", "Tab 10", "NXTPAPER 10", "Otro modelo / escribir manualmente"],
                },
                "Consola de videojuegos": {
                    "Sony PlayStation": ["PlayStation 4", "PlayStation 4 Slim", "PlayStation 4 Pro", "PlayStation 5", "PlayStation 5 Slim", "PlayStation 5 Pro", "PS Vita", "Otro modelo / escribir manualmente"],
                    "Microsoft Xbox": ["Xbox One", "Xbox One S", "Xbox One X", "Xbox Series S", "Xbox Series X", "Otro modelo / escribir manualmente"],
                    "Nintendo": ["Nintendo Switch", "Nintendo Switch Lite", "Nintendo Switch OLED", "Nintendo Switch 2", "Wii", "Wii U", "3DS", "Otro modelo / escribir manualmente"],
                    "Valve Steam Deck": ["Steam Deck 64 GB", "Steam Deck 256 GB", "Steam Deck 512 GB", "Steam Deck OLED", "Otro modelo / escribir manualmente"],
                    "Asus ROG": ["ROG Ally", "ROG Ally X", "Otro modelo / escribir manualmente"],
                    "Lenovo Legion Go": ["Legion Go", "Legion Go S", "Otro modelo / escribir manualmente"],
                },
                "Otro dispositivo": {},
            }
            marcas_equipo = marcas_por_tipo.get(tipo_dispositivo, marcas_por_tipo["Celular"])
            modelos_por_marca = dict(modelos_por_marca)
            modelos_por_marca.update(modelos_adicionales_por_tipo.get(tipo_dispositivo, {}))
            colores_marcas = {
                "Samsung": ("#2877e8", "#d8e8ff"), "Apple": ("#9ca3af", "#f3f4f6"),
                "Xiaomi": ("#f97316", "#ffdfc7"), "Motorola": ("#3b82f6", "#dbeafe"),
                "Huawei": ("#e11d48", "#ffd2dc"), "Oppo": ("#16a34a", "#c9f7d7"),
                "Tecno": ("#06b6d4", "#c9f8ff"), "Infinix": ("#8b5cf6", "#e4d9ff"),
                "Honor": ("#2563eb", "#d7e5ff"), "Nokia": ("#0284c7", "#cdefff"),
                "Vivo": ("#0ea5e9", "#d3f1ff"), "Realme": ("#facc15", "#fff3b0"),
                "ZTE": ("#dc2626", "#ffd4d4"), "Alcatel": ("#f59e0b", "#ffe8ae"),
                "Google Pixel": ("#34a853", "#d5f5dc"), "OnePlus": ("#ef4444", "#ffd5d5"),
                "itel": ("#0ea5e9", "#d5f1ff"),
                "Otra marca / escribir manualmente": ("#94a3b8", "#e2e8f0"),
            }
            colores_marcas.update({
                "HP": ("#0096d6", "#d5f3ff"), "Lenovo": ("#e2231a", "#ffd9d6"),
                "Dell": ("#007db8", "#d7f0ff"), "Asus": ("#111827", "#dbe3f0"),
                "Acer": ("#83b81a", "#e8f6c5"), "MSI": ("#e11d48", "#ffd6df"),
                "Microsoft Surface": ("#107c10", "#d8f3d8"), "Amazon": ("#ff9900", "#ffebc7"),
                "TCL": ("#1479ff", "#dbeaff"), "Sony PlayStation": ("#003791", "#d9e5ff"),
                "Microsoft Xbox": ("#107c10", "#d8f3d8"), "Nintendo": ("#e60012", "#ffd5d8"),
                "Valve Steam Deck": ("#1b2838", "#d9e2ec"), "Asus ROG": ("#8b0000", "#ffd4d4"),
                "Lenovo Legion Go": ("#e2231a", "#ffd9d6"),
            })
            simbolos_marcas = {
                "Samsung": "🔵", "Apple": "⚪", "Xiaomi": "🟠", "Motorola": "🔷",
                "Huawei": "🔴", "Oppo": "🟢", "Tecno": "🔹", "Infinix": "🟣",
                "Honor": "🔷", "Nokia": "🔵", "Vivo": "🔹", "Realme": "🟡",
                "ZTE": "🔴", "Alcatel": "🟠", "Google Pixel": "🟢", "OnePlus": "🔴", "itel": "🔷",
                "Otra marca / escribir manualmente": "⚪",
            }
            simbolos_marcas.update({
                "HP": "🔷", "Lenovo": "🔴", "Dell": "🔵", "Asus": "⚫", "Acer": "🟢",
                "MSI": "🔴", "Microsoft Surface": "🟩", "Amazon": "🟠", "TCL": "🔹",
                "Sony PlayStation": "🔵", "Microsoft Xbox": "🟢", "Nintendo": "🔴",
                "Valve Steam Deck": "⚫", "Asus ROG": "🔴", "Lenovo Legion Go": "🔴",
            })
            tipografias_marcas = {
                "Samsung": 'Arial, "Segoe UI", sans-serif',
                "Apple": '"Helvetica Neue", Arial, sans-serif',
                "Xiaomi": '"Trebuchet MS", Arial, sans-serif',
                "Motorola": '"Arial Rounded MT Bold", Arial, sans-serif',
                "Huawei": 'Georgia, "Times New Roman", serif',
                "Oppo": 'Verdana, Arial, sans-serif',
                "Tecno": '"Arial Black", Arial, sans-serif',
                "Infinix": '"Trebuchet MS", Arial, sans-serif',
                "Honor": '"Century Gothic", Arial, sans-serif',
                "Nokia": 'Tahoma, Arial, sans-serif',
                "Vivo": 'Calibri, Arial, sans-serif',
                "Realme": '"Arial Black", Arial, sans-serif',
                "ZTE": 'Arial, sans-serif',
                "Alcatel": 'Verdana, Arial, sans-serif',
                "Google Pixel": '"Google Sans", Arial, sans-serif',
                "OnePlus": '"Segoe UI", Arial, sans-serif',
                "itel": '"Trebuchet MS", Arial, sans-serif',
                "Otra marca / escribir manualmente": '"Segoe UI", Arial, sans-serif',
            }
            tipografias_marcas.update({
                "HP": 'Arial, sans-serif', "Lenovo": '"Segoe UI", Arial, sans-serif',
                "Dell": 'Arial, sans-serif', "Asus": '"Segoe UI", Arial, sans-serif',
                "Acer": 'Arial, sans-serif', "MSI": '"Arial Black", Arial, sans-serif',
                "Microsoft Surface": '"Segoe UI", Arial, sans-serif', "Amazon": 'Arial, sans-serif',
                "TCL": 'Arial, sans-serif', "Sony PlayStation": 'Arial, sans-serif',
                "Microsoft Xbox": '"Segoe UI", Arial, sans-serif', "Nintendo": 'Arial, sans-serif',
                "Valve Steam Deck": 'Arial, sans-serif', "Asus ROG": '"Arial Black", Arial, sans-serif',
                "Lenovo Legion Go": '"Segoe UI", Arial, sans-serif',
            })
            css_capsulas_marcas = ["<style>"]
            for marca_css, (color_css, fondo_css) in colores_marcas.items():
                slug_css = "".join(ch if ch.isalnum() else "_" for ch in marca_css.lower()).strip("_")
                fuente_css = tipografias_marcas.get(marca_css, '"Segoe UI", Arial, sans-serif')
                css_capsulas_marcas.append(
                    f'.st-key-marca_capsula_{fc}_{slug_css} button {{'
                    f'background:{color_css} !important; border:2px solid {fondo_css} !important; '
                    f'border-radius:999px !important; color:#ffffff !important; '
                    f'-webkit-text-fill-color:#ffffff !important; font-weight:900 !important; '
                    f'box-shadow:0 0 11px {color_css}99 !important; padding:0 12px !important; '
                    f'white-space:nowrap !important; width:auto !important; min-width:0 !important; '
                    f'font-family:{fuente_css} !important; letter-spacing:.01em !important;'
                    f'}}'
                )
                css_capsulas_marcas.append(
                    f'.st-key-marca_capsula_{fc}_{slug_css} button * {{'
                    f'color:#ffffff !important; -webkit-text-fill-color:#ffffff !important; font-weight:900 !important; '
                    f'font-family:{fuente_css} !important;}}'
                )
            css_capsulas_marcas.append("</style>")
            st.markdown("".join(css_capsulas_marcas), unsafe_allow_html=True)
            st.markdown("<div class='lbl-celeste'>🏷️ MARCA DEL EQUIPO *</div>", unsafe_allow_html=True)
            if st.session_state.get(marca_key) not in marcas_equipo:
                st.session_state[marca_key] = marcas_equipo[0]
            marca_seleccionada = st.session_state[marca_key]
            selector_marcas_key = f"mostrar_marcas_{fc}"
            if selector_marcas_key not in st.session_state:
                st.session_state[selector_marcas_key] = False
            color_actual, fondo_actual = colores_marcas.get(marca_seleccionada, ("#94a3b8", "#3a4a61"))
            fuente_actual = tipografias_marcas.get(marca_seleccionada, '"Segoe UI", Arial, sans-serif')
            fuente_actual_html = fuente_actual.replace('"', '&quot;')
            etiquetas_marcas = {
                "Sony PlayStation": "PlayStation",
                "Microsoft Xbox": "Xbox",
                "Valve Steam Deck": "Steam Deck",
                "Lenovo Legion Go": "Legion Go",
                "Asus ROG": "ROG",
                "Microsoft Surface": "Surface",
            }
            marca_visible = etiquetas_marcas.get(marca_seleccionada, marca_seleccionada)
            with st.container(horizontal=True, horizontal_alignment="left", gap="small"):
                if st.button(
                    "🏷️  SELECCIONAR MARCA",
                    key=f"abrir_selector_marca_{fc}",
                    help="Pulsa para mostrar u ocultar la lista de marcas",
                    type="secondary",
                ):
                    st.session_state[selector_marcas_key] = not st.session_state[selector_marcas_key]
                    st.rerun(scope="app")
                st.markdown(
                    f'<span style="display:inline-block;padding:7px 13px;border-radius:999px;background:{color_actual};'
                    f'border:2px solid {fondo_actual};color:#fff;font-weight:900;font-family:{fuente_actual_html};'
                    f'box-shadow:0 0 10px {color_actual}99;">'
                    f'{simbolos_marcas.get(marca_seleccionada, "⚪")} Marca activa: {escape(marca_visible)}</span>',
                    unsafe_allow_html=True,
                )
            # Cápsulas reales, como las de los estados del módulo Servicios,
            # pero ocultas hasta que el usuario abra el selector.
            if st.session_state[selector_marcas_key]:
                # Tres cápsulas por fila para mantener una cuadrícula ordenada
                # en celulares, computadores, tablets y consolas.
                for inicio_marcas in range(0, len(marcas_equipo), 3):
                    with st.container(horizontal=True, horizontal_alignment="left", gap="small"):
                        for indice_marca, marca in enumerate(marcas_equipo[inicio_marcas:inicio_marcas + 3], start=inicio_marcas):
                            marca_slug = "".join(ch if ch.isalnum() else "_" for ch in marca.lower()).strip("_")
                            with st.container(key=f"marca_capsula_{fc}_{marca_slug}"):
                                if st.button(
                                    f"{simbolos_marcas.get(marca, '⚪')}  {etiquetas_marcas.get(marca, marca)}",
                                    key=f"marca_btn_{fc}_{indice_marca}",
                                    help=f"Seleccionar marca {marca}",
                                    type="secondary",
                                ):
                                    st.session_state[marca_key] = marca
                                    st.session_state[selector_marcas_key] = False
                                    st.session_state[f"modelo_manual_activo_{fc}"] = False
                                    modelos_nueva_marca = modelos_por_marca.get(marca, ["Escribir modelo manualmente"])
                                    manual_nuevo = next(
                                        (opcion for opcion in modelos_nueva_marca if "manual" in str(opcion).lower()),
                                        None,
                                    )
                                    st.session_state[f"modelo_eq_{fc}"] = (
                                        modelos_nueva_marca[1] if manual_nuevo and len(modelos_nueva_marca) > 1 else modelos_nueva_marca[0]
                                    )
                                    st.session_state.pop(f"modelo_manual_{fc}", None)
                                    st.rerun(scope="app")
            marca_seleccionada = st.session_state[marca_key]
            modelos_disponibles = modelos_por_marca.get(marca_seleccionada, ["Escribir modelo manualmente"])
            opciones_manuales_modelo = [
                opcion for opcion in modelos_disponibles if "manual" in str(opcion).lower()
            ]
            opciones_normales_modelo = [
                opcion for opcion in modelos_disponibles if "manual" not in str(opcion).lower()
            ]
            # La opción manual queda siempre visible al inicio de la lista.
            modelos_disponibles = opciones_manuales_modelo + opciones_normales_modelo
            opciones_modelo_manual = ("Otro modelo / escribir manualmente", "Escribir modelo manualmente")
            modelo_manual_activo_key = f"modelo_manual_activo_{fc}"
            modelo_manual_activo = bool(st.session_state.get(modelo_manual_activo_key, False))
            modelo_guardado = st.session_state.get(f"modelo_eq_{fc}", "")
            if modelo_guardado in opciones_modelo_manual:
                st.session_state[modelo_manual_activo_key] = True
                modelo_manual_activo = True
                st.session_state[f"modelo_manual_opcion_{fc}"] = modelo_guardado
            if modelo_manual_activo:
                # Al elegir la opción manual, el selector ocupa el mismo lugar
                # y se convierte directamente en un campo de escritura.
                modelo_seleccionado = st.session_state.get(
                    f"modelo_manual_opcion_{fc}",
                    opciones_manuales_modelo[0] if opciones_manuales_modelo else "Otro modelo / escribir manualmente",
                )
                modelo_manual = st.text_input(
                    "Modelo del equipo *",
                    placeholder="Escriba aquí el modelo que no aparece en la lista",
                    key=f"modelo_manual_{fc}",
                    help="Este campo reemplaza temporalmente la lista para escribir el modelo exacto.",
                )
            else:
                if modelo_guardado not in modelos_disponibles:
                    st.session_state[f"modelo_eq_{fc}"] = (
                        opciones_normales_modelo[0]
                        if opciones_normales_modelo
                        else (opciones_manuales_modelo[0] if opciones_manuales_modelo else "")
                    )
                modelo_seleccionado = st.selectbox(
                    "Modelo del equipo *",
                    options=modelos_disponibles,
                    key=f"modelo_eq_{fc}",
                )
                if modelo_seleccionado in opciones_modelo_manual:
                    st.session_state[modelo_manual_activo_key] = True
                    st.session_state[f"modelo_manual_opcion_{fc}"] = modelo_seleccionado
                else:
                    st.session_state[modelo_manual_activo_key] = False
                modelo_manual = ""
            marca_manual = ""
            if marca_seleccionada == "Otra marca / escribir manualmente":
                marca_manual = st.text_input("Escriba la marca", placeholder="Marca no incluida", key=f"marca_manual_{fc}")
            marca_final = marca_manual.strip() if marca_seleccionada == "Otra marca / escribir manualmente" else marca_seleccionada
            modelo_manual_guardado = str(st.session_state.get(f"modelo_manual_{fc}", "") or "").strip()
            modelo_final = (
                modelo_manual_guardado or modelo_manual.strip()
                if modelo_seleccionado in opciones_modelo_manual
                else modelo_seleccionado
            )
            equipo_base = " ".join(parte for parte in (marca_final, modelo_final) if parte and "manualmente" not in parte.lower()).strip()
            ot_equipo = " - ".join(parte for parte in (tipo_final, equipo_base) if parte).strip()

        with col_b3:
            st.markdown('<div class="lbl-amarillo">COSTOS Y SEGURIDAD</div>', unsafe_allow_html=True)
            sub_c1, sub_c2 = st.columns(2)
            with sub_c1:
                ot_costo_str = st.text_input("Precio", placeholder="Precio", key=f"t_cos_{fc}")
            with sub_c2:
                ot_abono_str = st.text_input("Abono", placeholder="Abono", key=f"t_abo_{fc}")

            ot_imei = st.text_input("IMEI / Serial", placeholder="IMEI / Serial", key=f"t_im_{fc}")
            
            ot_patron_txt = st.text_input(
                "PIN o contraseña (si no usa patrón)",
                placeholder="Ejemplo: 2580 o contraseña del equipo",
                key=f"t_pat_{fc}",
                help="Escriba aquí el PIN o la contraseña cuando el equipo no tenga un patrón dibujado.",
            )

        st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
        st.markdown("<div class='lbl-celeste'>📦 Productos utilizados en la reparación</div>", unsafe_allow_html=True)
        st.caption("Selecciona el producto por código o nombre. Al guardar la orden se descontará del inventario y quedará registrado en el historial.")
        conn_mat = obtener_conexion()
        cur_mat = conn_mat.cursor()
        cur_mat.execute("SELECT id, codigo, nombre, precio_venta, stock FROM productos WHERE stock > 0 ORDER BY nombre ASC")
        productos_materiales = cur_mat.fetchall()
        conn_mat.close()

        opciones_materiales = {"-- No agregar producto --": None}
        for producto in productos_materiales:
            producto_id, producto_codigo, producto_nombre, producto_precio, producto_stock = producto
            etiqueta_producto = (
                f"{producto_codigo or 'SIN CÓDIGO'} — {producto_nombre} "
                f"(${float(producto_precio or 0):,.2f}, stock: {int(producto_stock or 0)})"
            )
            opciones_materiales[etiqueta_producto] = producto

        mat_col1, mat_col2, mat_col3 = st.columns([3, 1, 1])
        with mat_col1:
            material_seleccionado = st.selectbox(
                "Producto del inventario",
                options=list(opciones_materiales.keys()),
                key=f"material_select_{fc}",
            )
        producto_actual = opciones_materiales.get(material_seleccionado)
        stock_actual_material = int(producto_actual[4] or 0) if producto_actual else 1
        with mat_col2:
            cantidad_material = st.number_input(
                "Cantidad",
                min_value=1,
                max_value=max(stock_actual_material, 1),
                value=1,
                step=1,
                key=f"material_cantidad_{fc}",
            )
        with mat_col3:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("➕ Agregar", key=f"agregar_material_{fc}", use_container_width=True):
                if producto_actual:
                    material_id, material_codigo, material_nombre, material_precio, material_stock = producto_actual
                    existente = next((m for m in st.session_state.materiales_orden if m["id"] == material_id), None)
                    cantidad_nueva = int(cantidad_material) + (int(existente["cantidad"]) if existente else 0)
                    if cantidad_nueva > int(material_stock or 0):
                        st.error(f"Stock insuficiente. Disponible: {int(material_stock or 0)}.")
                    else:
                        if existente:
                            existente["cantidad"] = cantidad_nueva
                            existente["total"] = cantidad_nueva * float(material_precio or 0)
                        else:
                            st.session_state.materiales_orden.append({
                                "id": material_id,
                                "codigo": material_codigo or "",
                                "nombre": material_nombre or "",
                                "precio": float(material_precio or 0),
                                "cantidad": int(cantidad_material),
                                "total": int(cantidad_material) * float(material_precio or 0),
                            })
                        st.rerun()

        if st.session_state.materiales_orden:
            total_materiales_orden = sum(float(m["total"]) for m in st.session_state.materiales_orden)
            for indice_material, material in enumerate(st.session_state.materiales_orden):
                material_col1, material_col2, material_col3 = st.columns([4, 1, 1])
                with material_col1:
                    st.write(f"{material['codigo']} — {material['nombre']}")
                with material_col2:
                    st.write(f"{material['cantidad']} × ${material['precio']:,.2f}")
                with material_col3:
                    if st.button("❌", key=f"quitar_material_{fc}_{indice_material}"):
                        st.session_state.materiales_orden.pop(indice_material)
                        st.rerun()
            st.markdown(f"**Total de materiales registrados:** ${total_materiales_orden:,.2f}")
        else:
            st.info("No hay productos agregados a esta orden.")
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
        st.markdown("<div class='lbl-celeste'>🔐 Dibujar Patrón de Desbloqueo (Opcional)</div>", unsafe_allow_html=True)
        patron_col_1, patron_col_2 = st.columns([3, 1])
        with patron_col_1:
            val_lienzo_canvas = renderizar_lienzo_patron(st.session_state.patron_secuencia)
            if val_lienzo_canvas and isinstance(val_lienzo_canvas, str):
                st.session_state.patron_secuencia = val_lienzo_canvas
        with patron_col_2:
            if st.button("🧹 Limpiar Patrón", key=f"btn_limpiar_pat_{fc}", use_container_width=True):
                st.session_state.patron_secuencia = ""
                st.session_state.patron_reset_token = int(st.session_state.get("patron_reset_token", 0)) + 1
                st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
        st.markdown("<div class='lbl-celeste'>✍️ Firma del Cliente (Digital / Táctil / Mouse)</div>", unsafe_allow_html=True)
        st.caption("Firme con tranquilidad trazo por trazo (puede levantar el dedo o mouse sin perder la firma):")
        
        firma_col_1, firma_col_2 = st.columns([3, 1])
        with firma_col_1:
            val_firma_canvas = renderizar_pad_firma(st.session_state.firma_secuencia)
            if val_firma_canvas and isinstance(val_firma_canvas, str):
                st.session_state.firma_secuencia = val_firma_canvas
        with firma_col_2:
            if st.button("🧹 Limpiar Firma", key=f"btn_limpiar_firma_{fc}", use_container_width=True):
                st.session_state.firma_secuencia = ""
                st.rerun()

        if st.session_state.firma_secuencia:
            st.success("✓ Firma capturada correctamente")

        ot_notas = st.text_input("Notas adicionales / Chequeo físico", placeholder="Notas adicionales / Chequeo físico", key=f"t_not_{fc}")
        st.markdown('</div>', unsafe_allow_html=True)

        fotos_ingreso = st.file_uploader(
            "📷 Evidencias fotográficas de ingreso (opcional)",
            type=["jpg", "jpeg", "png", "webp"],
            accept_multiple_files=True,
            key=f"fotos_ingreso_{fc}",
            help="Puedes seleccionar varias fotos del equipo al momento de recibirlo.",
        )

        st.markdown("<br>", unsafe_allow_html=True)
        col_btn_reg_left, col_btn_reg1, col_btn_reg_right = st.columns([2, 1, 2])
        with col_btn_reg1:
            if st.button("💾  GUARDAR ORDEN", type="secondary", use_container_width=True, key=f"t_btn_save_{fc}"):
                patron_escrito = ot_patron_txt.strip() if ot_patron_txt else ""
                patron_dibujado = st.session_state.patron_secuencia.strip()
                patron_guardar = (
                    f"PIN:{patron_escrito}"
                    if patron_escrito
                    else (f"PATRON:{patron_dibujado}" if patron_dibujado else "")
                )
                firma_guardar = st.session_state.firma_secuencia if isinstance(st.session_state.firma_secuencia, str) else ""
                
                def limpiar_monto(val_txt):
                    if not val_txt: return 0.0
                    try:
                        limpio = str(val_txt).replace('$', '').strip()
                        if '.' in limpio and ',' in limpio:
                            limpio = limpio.replace('.', '').replace(',', '.')
                        elif limpio.count('.') > 1:
                            limpio = limpio.replace('.', '', limpio.count('.') - 1)
                        elif ',' in limpio and '.' not in limpio:
                            limpio = limpio.replace(',', '.')
                        return float(limpio)
                    except:
                        return 0.0

                val_costo = limpiar_monto(ot_costo_str)
                val_abono = limpiar_monto(ot_abono_str)

                if ot_cliente and ot_equipo and ot_falla:
                    conn = obtener_conexion()
                    cursor = conn.cursor()
                    fecha_ahora = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
                    token_seguimiento_nuevo = secrets.token_urlsafe(24)
                    for material in st.session_state.materiales_orden:
                        cursor.execute("SELECT stock FROM productos WHERE id = ?", (material["id"],))
                        fila_stock = cursor.fetchone()
                        stock_disponible = int(fila_stock[0] or 0) if fila_stock else 0
                        if stock_disponible < int(material["cantidad"]):
                            conn.close()
                            st.error(
                                f"Stock insuficiente para {material['nombre']}. "
                                f"Disponible: {stock_disponible}."
                            )
                            st.stop()
                    cursor.execute('''INSERT INTO ordenes_servicio (cliente, cedula, telefono, direccion, equipo, imei, falla, costo, abono, estado, pin_patron, detalles_chequeo, foto_path, fecha, firma_path, seguimiento_token)
                                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                                   (ot_cliente, ot_cedula, ot_tel, ot_dir, ot_equipo, ot_imei, ot_falla, val_costo, val_abono, "PENDIENTE", patron_guardar, ot_notas, "", fecha_ahora, firma_guardar, token_seguimiento_nuevo))
                    
                    # Obtener el ID real asignado por la base de datos.
                    # Con Turso/libSQL, last_insert_rowid() puede devolver 0 aunque
                    # la inserción haya sido exitosa; lastrowid es la fuente correcta.
                    nueva_id = getattr(cursor, "lastrowid", None)
                    if not nueva_id:
                        cursor.execute("SELECT id FROM ordenes_servicio ORDER BY id DESC LIMIT 1")
                        fila_id = cursor.fetchone()
                        nueva_id = fila_id[0] if fila_id else None
                    if not nueva_id:
                        raise RuntimeError("No se pudo obtener el número de la orden creada.")
                    nueva_id = int(nueva_id)

                    if st.session_state.materiales_orden:
                        referencia_materiales = f"ORDEN-{nueva_id:04d}-{fecha_ahora.replace('-', '').replace(':', '').replace(' ', '')}"
                        notas_materiales = f"Material utilizado en la Orden #{nueva_id:04d}"
                        for material in st.session_state.materiales_orden:
                            cursor.execute(
                                "UPDATE productos SET stock = stock - ? WHERE id = ? AND stock >= ?",
                                (int(material["cantidad"]), material["id"], int(material["cantidad"])),
                            )
                            cursor.execute(
                                "INSERT INTO ventas (codigo, nombre, cantidad, total, imei1, imei2, prestamo, notas, fecha, cliente, cedula, telefono, venta_ref, recibido, vuelto, orden_id, tipo_venta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (
                                    material["codigo"],
                                    material["nombre"],
                                    int(material["cantidad"]),
                                    float(material["total"]),
                                    ot_imei,
                                    "",
                                    0,
                                    notas_materiales,
                                    fecha_ahora,
                                    ot_cliente.strip(),
                                    ot_cedula.strip() or "N/A",
                                    ot_tel.strip() or "N/A",
                                    referencia_materiales,
                                    0.0,
                                    0.0,
                                    nueva_id,
                                    "MATERIAL REPARACION",
                                ),
                            )

                    registrar_puntos(
                        conn,
                        ot_cedula,
                        ot_cliente,
                        ot_tel,
                        val_abono,
                        "ORDEN_ABONO",
                        f"{nueva_id}-INICIAL",
                        f"Abono inicial de la Orden #{nueva_id:04d}",
                    )

                    for foto in fotos_ingreso or []:
                        contenido_foto = foto.getvalue()
                        if contenido_foto:
                            cursor.execute(
                                "INSERT INTO evidencias_orden (orden_id, nombre_archivo, contenido, tipo_mime, fecha) VALUES (?, ?, ?, ?, ?)",
                                (nueva_id, foto.name, contenido_foto, foto.type or "image/jpeg", fecha_ahora),
                            )
                    conn.commit()
                    conn.close()
                    materiales_guardados = [dict(material) for material in st.session_state.materiales_orden]
                    st.session_state.materiales_orden = []

                    telefono_nueva_orden = re.sub(r"\D", "", str(ot_tel or ""))
                    if telefono_nueva_orden:
                        try:
                            encabezados_app = dict(st.context.headers)
                        except Exception:
                            encabezados_app = {}
                        host_app = encabezados_app.get("X-Forwarded-Host") or encabezados_app.get("Host") or "datacontroljd.streamlit.app"
                        host_app = str(host_app).split(",")[0].strip()
                        url_seguimiento_nueva = f"https://{host_app}/?seguimiento={quote(token_seguimiento_nuevo)}"
                        if str(ot_cedula or "").strip():
                            acceso_seguimiento = "los últimos 4 dígitos de su cédula"
                        else:
                            acceso_seguimiento = "su nombre completo o los últimos 4 dígitos del teléfono registrado"
                        mensaje_nueva_orden = (
                            f"Apreciado(a) {ot_cliente}, se ha generado una orden de servicio "
                            f"para su equipo {ot_equipo}. Su número de orden es #{nueva_id:04d}.\n\n"
                            f"Consulta el estado de tu equipo aquí:\n{url_seguimiento_nueva}\n\n"
                            f"Para ingresar, usa el número de orden {nueva_id:04d} y {acceso_seguimiento}.\n\n"
                            "El estado se actualizará mientras el equipo permanezca en reparación. Gracias por confiar en nosotros."
                        )
                        st.session_state.whatsapp_nueva_orden = (
                            f"https://api.whatsapp.com/send?phone=57{telefono_nueva_orden}"
                            f"&text={quote(mensaje_nueva_orden)}"
                        )
                    else:
                        st.session_state.whatsapp_nueva_orden = None

                    st.success("¡Orden de servicio guardada con éxito!")
                    
                    st.session_state.patron_secuencia = ""
                    st.session_state.patron_reset_token = int(st.session_state.get("patron_reset_token", 0)) + 1
                    st.session_state.firma_secuencia = ""
                    st.session_state.val_ced = ""
                    st.session_state.val_nom = ""
                    st.session_state.val_tel = ""
                    st.session_state.val_dir = ""
                    st.session_state.form_counter += 1
                    
                    st.session_state.recibo_taller = {
                        "id": nueva_id, "cliente": ot_cliente, "cedula": ot_cedula, "telefono": ot_tel,
                        "equipo": ot_equipo, "imei": ot_imei, "falla": ot_falla, "costo": val_costo,
                        "abono": val_abono, "estado": "PENDIENTE", "patron": patron_guardar,
                        "chequeo": ot_notas, "fecha": fecha_ahora, "firma": firma_guardar,
                        "materiales": materiales_guardados,
                    }
                    st.rerun()
                else:
                    st.error("Cliente, modelo del equipo y falla son requeridos.")
        
        whatsapp_nueva_orden = st.session_state.pop("whatsapp_nueva_orden", None)
        if whatsapp_nueva_orden:
            st.markdown(
                f"<a href='{whatsapp_nueva_orden}' target='_blank' onclick='this.remove();' "
                "style='background:#25d366;color:white;padding:10px 16px;"
                "border-radius:6px;text-decoration:none;font-weight:bold;"
                "display:inline-block;margin:8px 0;'>"
                "💬 Enviar recepción por WhatsApp</a>",
                unsafe_allow_html=True,
            )

        if st.session_state.recibo_taller:
            rt = st.session_state.recibo_taller
            # Normalizar datos para evitar que la vista previa falle por
            # valores nulos o tipos numéricos entregados como texto.
            try:
                rt_id = int(rt.get("id") or 0)
            except (TypeError, ValueError):
                rt_id = 0
            try:
                rt_costo = float(rt.get("costo") or 0)
            except (TypeError, ValueError):
                rt_costo = 0.0
            try:
                rt_abono = float(rt.get("abono") or 0)
            except (TypeError, ValueError):
                rt_abono = 0.0
            saldo_r = rt_costo - rt_abono
            puntos_rt = obtener_puntos_cliente(rt.get("cedula"), rt.get("cliente"))
            fecha_taller_actual = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
            materiales_ticket = "\n".join(
                f" {material['cantidad']} x {material['nombre'][:30]}"
                for material in rt.get("materiales", [])
            )
            bloque_materiales_ticket = (
                f"\n PRODUCTOS UTILIZADOS:\n{materiales_ticket}\n------------------------------------------"
                if materiales_ticket else ""
            )

            with st.expander(f"🧾 RECIBO BÁSICO ORDEN #{rt_id:04d} — LISTO PARA IMPRIMIR", expanded=True):
                if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
                    col_tr1, col_tr2, col_tr3 = st.columns([2, 1, 2])
                    with col_tr2:
                        st.image(cfg['logo_path'], width=100)

                ticket_taller_str = f"""
==========================================
   {cfg['empresa']}
  {cfg['propietario']}
 NIT/CC: {cfg['nit']}
        {cfg['direccion']}
        Cel: {cfg['telefono']}
==========================================
 ORDEN DE SERVICIO N°: {rt_id:04d}
 FECHA: {fecha_taller_actual}
------------------------------------------
 CLIENTE: {rt['cliente']}
 CÉDULA:  {rt['cedula']} | TEL: {rt['telefono']}
 EQUIPO:  {rt['equipo']}
	IMEI:    {rt['imei']}
	FALLA:   {rt['falla']}
	SEGURIDAD/PATRÓN: {seguridad_visible(rt['patron'])}
	NOTAS:   {rt['chequeo']}
	{bloque_materiales_ticket}
	------------------------------------------
 COSTO TOTAL: ${rt_costo:,.2f}
 TOTAL ABONADO: ${rt_abono:,.2f}
 SALDO PENDIENTE: ${saldo_r:,.2f}
 ESTADO ACTUAL: {rt['estado']}
 PUNTOS ACUMULADOS: {puntos_rt}
==========================================
{cfg['garantia_taller']}
------------------------------------------
   ¡GRACIAS POR PREFERIRNOS!
==========================================
                """

                fecha_ingreso_taller = str(rt.get("fecha") or fecha_taller_actual).replace("T", " ")[:16]

                def ajustar_lineas_ticket(texto, ancho=34):
                    """Envuelve líneas largas sin reducir la fuente ni cortar caracteres."""
                    resultado = []
                    for linea in str(texto).splitlines():
                        limpia = linea.strip()
                        if not limpia:
                            resultado.append("")
                        elif set(limpia) <= {"-", "="}:
                            resultado.append(limpia)
                        else:
                            partes = textwrap.wrap(
                                limpia, width=ancho, break_long_words=True,
                                break_on_hyphens=False, replace_whitespace=False,
                                drop_whitespace=True
                            ) or [""]
                            resultado.extend(partes)
                    return "\n".join(resultado)

                ticket_cliente_impresion = f"""
==========================================
   {cfg['empresa']}
  {cfg['propietario']}
 NIT/CC: {cfg['nit']}
        {cfg['direccion']}
        Cel: {cfg['telefono']}
==========================================
 ORDEN DE SERVICIO N°: {rt_id:04d}
 FECHA INGRESO: {fecha_ingreso_taller}
 FECHA COPIA:   {fecha_taller_actual[:16]}
------------------------------------------
 CLIENTE: {rt['cliente']}
 CÉDULA: {rt['cedula']}
 TELÉFONO: {rt['telefono']}
 EQUIPO: {rt['equipo']}
 IMEI: {rt['imei']}
 FALLA: {rt['falla']}
 NOTAS: {rt['chequeo']}
------------------------------------------
 COSTO TOTAL: ${rt_costo:,.2f}
 TOTAL ABONADO: ${rt_abono:,.2f}
 SALDO PENDIENTE: ${saldo_r:,.2f}
 ESTADO ACTUAL: {rt['estado']}
 PUNTOS ACUMULADOS: {puntos_rt}
==========================================
{cfg['garantia_taller']}
------------------------------------------
 COPIA PARA EL CLIENTE
 ¡GRACIAS POR PREFERIRNOS!
""".strip()
                ticket_cliente_impresion = ajustar_lineas_ticket(ticket_cliente_impresion)

                st.text_area("Ticket Taller", value=ticket_taller_str.strip(), height=260, disabled=True, key="txt_ticket_tall_gen")
                
                logo_base64_str = ""
                if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
                    try:
                        with open(cfg['logo_path'], "rb") as img_file:
                            logo_base64_str = base64.b64encode(img_file.read()).decode('utf-8')
                    except:
                        logo_base64_str = ""

                col_imp1, col_imp2 = st.columns(2)
                with col_imp1:
                    if st.button("🖨️ Imprimir Recibo de Orden", type="primary", use_container_width=True, key="btn_imprimir_recibo_taller_directo"):
                        logo_html = f'<div style="text-align: center; margin: 0; padding: 0; line-height: 0;"><img src="data:image/png;base64,{logo_base64_str}" style="width: 65px; height: 65px; object-fit: contain; display: block; margin: 0 auto;" /></div>' if logo_base64_str else ''
                        
                        conn_f = obtener_conexion()
                        cur_f = conn_f.cursor()
                        cur_f.execute("SELECT firma_path FROM ordenes_servicio WHERE id = ?", (rt_id,))
                        res_f = cur_f.fetchone()
                        conn_f.close()
                        
                        firma_url_final = res_f[0] if res_f and res_f[0] else rt.get('firma', '')
                        
                        firma_html = ""
                        if firma_url_final and str(firma_url_final).startswith('data:image'):
                            firma_html = f'<div style="margin: 0; padding: 0; line-height: 0.95; text-align: center;"><p style="font-size: 10px; margin: 0 0 2px 0;">Firma del Cliente:</p><img src="{firma_url_final}" style="max-width: 130px; max-height: 14mm; height: auto; display: inline-block; border-bottom: 1px solid #000;" /></div>'
                        else:
                            firma_html = '<div style="margin: 0; padding: 0; line-height: 0.95; text-align: center; font-size: 10px;">Firma del Cliente:<br><span style="display: inline-block; width: 62mm; border-bottom: 1px solid #000; height: 4mm;"></span><br>Firma manual</div>'

                        cierre_html = '<div style="width: 78mm; max-width: 78mm; box-sizing: border-box; overflow-wrap: anywhere; text-align: center; font-family: Courier New, monospace; font-size: 3.2mm !important; line-height: 1.18 !important; font-weight: 900 !important; margin: 5px auto 2mm;">COPIA PARA EL CLIENTE<br>¡GRACIAS POR PREFERIRNOS!</div>'

                        components.html(f"""
                            <html lang="es">
                            <head>
                            <meta charset="utf-8">
                            <meta name="viewport" content="width=80mm, initial-scale=1, maximum-scale=1, user-scalable=no">
                            <style>
                                @page {{
                                    size: 80mm 175mm;
                                    margin: 0;
                                }}
                                html, body {{
                                    margin: 0;
                                    padding: 0;
                                    width: 80mm !important;
                                    background-color: #ffffff;
                                    height: auto !important;
                                    min-height: 0 !important;
                                    overflow-x: hidden;
                                    -webkit-text-size-adjust: 100%;
                                    text-size-adjust: 100%;
                                    display: block !important;
                                    position: relative;
                                    top: 0;
                                    height: auto !important;
                                    min-height: 0 !important;
                                }}
                                @media print {{
                                    html, body {{ height: fit-content !important; min-height: 0 !important; }}
                                }}
                                .print-wrapper {{
                                    width: 74mm;
                                    max-width: 74mm;
                                    margin: 0 auto;
                                    text-align: center;
                                    height: auto !important;
                                    min-height: 0 !important;
                                    padding: 0;
                                    display: block;
                                    vertical-align: top;
                                }}
                                .ticket-container {{
                                    text-align: left;
                                    font-family: 'Courier New', Courier, monospace;
                                    font-size: 3.2mm;
                                    line-height: 1.18;
                                    font-weight: bold;
                                    white-space: pre-wrap;
                                    overflow-wrap: anywhere;
                                    word-break: normal;
                                    display: block;
                                    width: 74mm;
                                    max-width: 74mm;
                                    overflow: visible;
                                    box-sizing: border-box;
                                    letter-spacing: 0;
                                    margin: 0;
                                    page-break-inside: auto;
                                    break-inside: auto;
                                }}
                            </style>
                            <script>
                                function imprimirReciboTermico() {{
                                    setTimeout(function() {{ window.print(); }}, 150);
                                }}
                            </script>
                            </head>
                            <body onload="imprimirReciboTermico()">
                                <div class="print-wrapper">
                                    {logo_html}
                                    <div class="ticket-container">{ticket_cliente_impresion}</div>
                                    {firma_html}
                                    
                                </div>
                            </body>
                            </html>
                        """, height=0)
                with col_imp2:
                    if st.button("Cerrar Recibo", key="btn_cerrar_recibo_tall"):
                        st.session_state.recibo_taller = None
                        st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)

# =========================================================
# 🛠️ PESTAÑA: SERVICIOS (GESTIÓN Y BANCO DE REPARACIÓN)
# =========================================================
if cfg['modo_taller'] == 1:
    if st.session_state.modulo_principal_activo == "servicios":
        if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
            col_tlg1, col_tlg2, col_tlg3 = st.columns([2, 1, 2])
            with col_tlg2:
                st.image(cfg['logo_path'], width=120)

        st.markdown('<div class="jd-card">', unsafe_allow_html=True)
        st.subheader("🛠️ Gestión de Servicios y Órdenes Registradas")
        
        mensaje_actualizacion = st.session_state.pop("mensaje_actualizacion", None)
        whatsapp_pendiente = st.session_state.pop("whatsapp_pendiente", None)
        if mensaje_actualizacion:
            st.success(mensaje_actualizacion)
        if whatsapp_pendiente:
            # Botón visible después de guardar. El clic del usuario abre
            # WhatsApp y evita el bloqueo de ventanas emergentes del navegador.
            st.markdown(
                f"<a href='{whatsapp_pendiente}' target='_blank' onclick='this.remove();' "
                "style='background:#25d366;color:white;padding:10px 16px;"
                "border-radius:6px;text-decoration:none;font-weight:bold;"
                "display:inline-block;margin:8px 0;'>"
                "💬 Abrir mensaje de WhatsApp</a>",
                unsafe_allow_html=True,
            )

        # Solo esta lista se actualiza automáticamente. Ventas, Crear Orden y
        # la ficha abierta no se vuelven a ejecutar cada 10 segundos.
        @st.fragment(run_every="10s")
        def mostrar_ordenes_actualizadas():
            busc_col1, busc_col2, busc_col3 = st.columns([1, 2, 2])
            with busc_col1:
                filtro_numero_orden = st.text_input(
                    "Número de orden",
                    placeholder="Ej: 34",
                    key="filtro_numero_orden",
                    help="Escribe 34 para buscar la orden #0034.",
                )
            with busc_col2:
                filtro_nombre_cliente = st.text_input(
                    "Nombre del cliente",
                    placeholder="Ej: Juan Pérez",
                    key="filtro_nombre_cliente",
                )
            with busc_col3:
                filtro_cedula_cliente = st.text_input(
                    "Cédula del cliente",
                    placeholder="Ej: 12345678",
                    key="filtro_cedula_cliente",
                )

            conn = obtener_conexion()
            query_base = "SELECT id as ID, cliente as Cliente, cedula as Cédula, telefono as Tel, equipo as Equipo, estado as Estado, fecha as Fecha, seguimiento_token as SeguimientoToken FROM ordenes_servicio WHERE 1=1"
            params = []
            # Acepta 34, 0034 o #0034 y los convierte al mismo ID de la orden.
            numero_orden_limpio = str(filtro_numero_orden or "").strip().replace("#", "")
            if numero_orden_limpio:
                if numero_orden_limpio.isdigit():
                    query_base += " AND id = ?"
                    params.append(int(numero_orden_limpio.lstrip("0") or "0"))
                else:
                    query_base += " AND 1 = 0"
            nombre_busqueda = " ".join(str(filtro_nombre_cliente or "").split())
            if nombre_busqueda:
                query_base += " AND LOWER(COALESCE(cliente, '')) LIKE LOWER(?)"
                params.append(f"%{nombre_busqueda}%")
            cedula_busqueda = "".join(str(filtro_cedula_cliente or "").split())
            if cedula_busqueda:
                query_base += " AND REPLACE(REPLACE(COALESCE(cedula, ''), ' ', ''), '-', '') LIKE ?"
                params.append(f"%{cedula_busqueda.replace('-', '')}%")
            query_base += " ORDER BY id DESC"
            df_ordenes_tabla = consultar_dataframe(conn, query_base, params)
            conn.close()
            # Las órdenes normales no generan consultas adicionales por fila.
            # Solo las órdenes antiguas sin token se completan una vez y en lote.
            df_ordenes_tabla = asegurar_tokens_seguimiento(df_ordenes_tabla)

            filtros_activos = any((numero_orden_limpio, nombre_busqueda, cedula_busqueda))
            if filtros_activos:
                if df_ordenes_tabla.empty:
                    st.warning("No se encontró ninguna orden con esos datos.")
                elif len(df_ordenes_tabla) == 1:
                    orden_encontrada = int(df_ordenes_tabla.iloc[0]["ID"])
                    st.success(f"Orden encontrada automáticamente: **#{orden_encontrada:04d}** — {df_ordenes_tabla.iloc[0]['Cliente']}")
                else:
                    st.info(f"Se encontraron **{len(df_ordenes_tabla)} órdenes**. La lista ya está filtrada.")

                # Resultado directo de la búsqueda: no depende de que el usuario
                # vuelva a pulsar la pestaña del estado para que aparezca la orden.
                st.markdown("#### 🔎 Resultado de la búsqueda")
                for _, resultado in df_ordenes_tabla.iterrows():
                    res_col1, res_col2, res_col3, res_col4, res_col5, res_col6 = st.columns([0.7, 2.2, 2.1, 1.7, 1.0, 1.7])
                    with res_col1:
                        st.markdown(f"**#{int(resultado['ID']):04d}**")
                    with res_col2:
                        st.markdown(str(resultado['Cliente'] or 'SIN CLIENTE'))
                    with res_col3:
                        st.markdown(str(resultado['Equipo'] or 'SIN EQUIPO'))
                    with res_col4:
                        st.markdown(etiqueta_estado_html(resultado['Estado']), unsafe_allow_html=True)
                    with res_col5:
                        if st.button("🛠️ Ficha", key=f"btn_busqueda_directa_{int(resultado['ID'])}"):
                            st.session_state.ficha_orden_id = int(resultado['ID'])
                            st.rerun()
                    with res_col6:
                        st.markdown(
                            construir_enlace_reenvio_seguimiento(
                                int(resultado['ID']), resultado['Cliente'], resultado['Tel'],
                                resultado['Equipo'], resultado['Cédula'], resultado['Estado'],
                                resultado['SeguimientoToken']
                            ), unsafe_allow_html=True
                        )
                    st.markdown("<hr style='margin: 2px 0 6px 0; border-color: #1f293d;'>", unsafe_allow_html=True)

            if "servicios_filtro_activo" not in st.session_state:
                st.session_state.servicios_filtro_activo = "proceso"

            filtro_activo = st.session_state.servicios_filtro_activo
            filtros_superiores = [
                ("proceso", "🔴  EN PROCESO", "Órdenes pendientes, en revisión o esperando repuesto"),
                ("sin_solucion", "🟠  SIN SOLUCIÓN", "Órdenes sin solución, incluso si ya fueron entregadas"),
                ("reparadas", "🔵  REPARADAS", "Órdenes reparadas"),
                ("entregadas", "🟢  ENTREGADAS", "Órdenes entregadas normalmente"),
                ("garantias", "🟣  GARANTÍAS", "Órdenes en garantía"),
                ("todas", "⚪  TODAS", "Mostrar todas las órdenes"),
            ]
            # La clave del contenedor permite colorear únicamente estos seis
            # botones, sin alterar los botones de Ventas o Inventario.
            with st.container(
                key="barra_filtros_servicios",
                horizontal=True,
                horizontal_alignment="left",
                gap="small",
            ):
                for filtro_id, filtro_label, filtro_help in filtros_superiores:
                    if st.button(
                        filtro_label,
                        key=f"filtro_servicios_{filtro_id}",
                        help=filtro_help,
                        type="secondary",
                    ):
                        st.session_state.servicios_filtro_activo = filtro_id
                        # Solo se vuelve a ejecutar este fragmento; no se
                        # recargan Ventas, Inventario ni Configuración.
                        st.rerun(scope="fragment")

            def mostrar_tabla_con_seleccion(df_sub, sufijo):
                if df_sub.empty:
                    st.info("No hay órdenes en esta sección.")
                    return
                with st.container(height=320):
                    for _, row in df_sub.iterrows():
                        col_row1, col_row2, col_row3, col_row4, col_row5, col_row6 = st.columns([0.7, 2.2, 2.1, 1.7, 1.0, 1.7])
                        with col_row1: st.markdown(f"**#{row['ID']:04d}**")
                        with col_row2: st.markdown(f"{row['Cliente']}")
                        with col_row3: st.markdown(f"{row['Equipo']}")
                        with col_row4: st.markdown(etiqueta_estado_html(row['Estado']), unsafe_allow_html=True)
                        with col_row5:
                            if st.button("🛠️ Ficha", key=f"btn_{sufijo}_{row['ID']}"):
                                st.session_state.ficha_orden_id = row['ID']
                                st.rerun()
                        with col_row6:
                            st.markdown(
                                construir_enlace_reenvio_seguimiento(
                                    int(row['ID']), row['Cliente'], row['Tel'], row['Equipo'],
                                    row['Cédula'], row['Estado'], row['SeguimientoToken']
                                ), unsafe_allow_html=True
                            )
                        st.markdown("<hr style='margin: 2px 0 6px 0; border-color: #1f293d;'>", unsafe_allow_html=True)

            if filtro_activo == "proceso":
                mostrar_tabla_con_seleccion(df_ordenes_tabla[df_ordenes_tabla['Estado'].isin(["PENDIENTE", "EN REVISIÓN", "ESPERANDO REPUESTO"])], "proceso")
            elif filtro_activo == "sin_solucion":
                mostrar_tabla_con_seleccion(df_ordenes_tabla[df_ordenes_tabla['Estado'].isin(["SIN SOLUCIÓN", "SIN SOLUCIÓN - ENTREGADO"])], "sin_solucion")
            elif filtro_activo == "reparadas":
                mostrar_tabla_con_seleccion(df_ordenes_tabla[df_ordenes_tabla['Estado'] == "REPARADO"], "reparadas")
            elif filtro_activo == "entregadas":
                mostrar_tabla_con_seleccion(df_ordenes_tabla[df_ordenes_tabla['Estado'] == "ENTREGADO"], "entregadas")
            elif filtro_activo == "garantias":
                mostrar_tabla_con_seleccion(df_ordenes_tabla[df_ordenes_tabla['Estado'] == "GARANTÍA"], "garantias")
            else:
                mostrar_tabla_con_seleccion(df_ordenes_tabla, "todas")

        mostrar_ordenes_actualizadas()

        st.markdown("---")

        # BANCO DE REPARACIÓN: se abre como ventana modal para no cargar debajo de la lista.
        @st.dialog("🛠️ Banco de reparación", width="large")
        def mostrar_ficha_modal(oid):
            conn = obtener_conexion()
            cursor = conn.cursor()
            cursor.execute("SELECT id, cliente, cedula, telefono, direccion, equipo, imei, falla, costo, abono, estado, pin_patron, detalles_chequeo, fecha, firma_path FROM ordenes_servicio WHERE id = ?", (oid,))
            ord_data = cursor.fetchone()
            conn.close()

            if ord_data:
                c_tot = float(ord_data[8]) if ord_data[8] else 0.0
                c_abo = float(ord_data[9]) if ord_data[9] else 0.0
                c_pen = c_tot - c_abo

                st.markdown(f"""
                    <div style="background:linear-gradient(145deg,#14233a,#0f1c2e); padding:22px; border-radius:16px; border:2px solid #4bd0dc; margin-top:20px; box-shadow:0 12px 32px rgba(0,0,0,.35);">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px; border-bottom:1px solid #2a3c54; padding-bottom:13px; margin-bottom:16px; flex-wrap:wrap;">
                            <h3 style="color:#4bd0dc; margin:0; font-size:24px; line-height:1.2; font-weight:850; letter-spacing:.01em;">🛠️ BANCO DE REPARACIÓN</h3>
                            <span style="display:inline-block; background:#347ff0; color:#fff; padding:7px 13px; border-radius:9px; font-size:20px; font-weight:850; letter-spacing:.04em; box-shadow:0 4px 12px rgba(52,127,240,.24);">ORDEN #{ord_data[0]:04d}</span>
                        </div>
                        <div style="display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:10px;">
                            <div style="background:#0c192a; border:1px solid #2a3c54; border-left:4px solid #efbb5c; border-radius:10px; padding:10px 12px;">
                                <div style="color:#efbb5c; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.05em;">Fecha de ingreso</div>
                                <div style="color:#ffffff; font-size:18px; font-weight:800; margin-top:3px;">{ord_data[13]}</div>
                            </div>
                            <div style="background:#0c192a; border:1px solid #2a3c54; border-left:4px solid #38bdf8; border-radius:10px; padding:10px 12px;">
                                <div style="color:#7dd3fc; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.05em;">Nombre del cliente</div>
                                <div style="color:#ffffff; font-size:19px; font-weight:850; margin-top:3px;">{ord_data[1] or 'No registrado'}</div>
                            </div>
                            <div style="background:#0c192a; border:1px solid #2a3c54; border-left:4px solid #38bdf8; border-radius:10px; padding:10px 12px;">
                                <div style="color:#7dd3fc; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.05em;">Cédula / NIT</div>
                                <div style="color:#ffffff; font-size:19px; font-weight:850; margin-top:3px;">{ord_data[2] or 'No registrada'}</div>
                            </div>
                            <div style="background:#0c192a; border:1px solid #2a3c54; border-left:4px solid #38bdf8; border-radius:10px; padding:10px 12px;">
                                <div style="color:#7dd3fc; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.05em;">Teléfono</div>
                                <div style="color:#ffffff; font-size:19px; font-weight:850; margin-top:3px;">{ord_data[3] or 'No registrado'}</div>
                            </div>
                            <div style="background:#0c192a; border:1px solid #2a3c54; border-left:4px solid #38bdf8; border-radius:10px; padding:10px 12px;">
                                <div style="color:#7dd3fc; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.05em;">Dirección</div>
                                <div style="color:#ffffff; font-size:17px; font-weight:800; line-height:1.25; margin-top:3px;">{ord_data[4] or 'No registrada'}</div>
                            </div>
                            <div style="background:#0c192a; border:1px solid #2a3c54; border-left:4px solid #8b5cf6; border-radius:10px; padding:10px 12px;">
                                <div style="color:#c4b5fd; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.05em;">Equipo / modelo</div>
                                <div style="color:#ffffff; font-size:21px; font-weight:900; line-height:1.2; margin-top:3px;">{ord_data[5] or 'Sin equipo registrado'}</div>
                            </div>
                        </div>
                        <div style="margin-top:12px; padding:12px 14px; background:#0c192a; border:1px solid #2a3c54; border-left:4px solid #64748b; border-radius:10px; color:#dbeafe;">
                            <div style="color:#93c5fd; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:.05em;">IMEI / referencia</div>
                            <div style="color:#ffffff; font-size:16px; font-weight:700; margin-top:3px;">{ord_data[6] or 'No registrado'}</div>
                        </div>
                        <div style="margin-top: 14px; padding: 12px 14px; background-color: #3b1118; border: 2px solid #ef4444; border-radius: 8px; color: #fecaca;">
                            <div style="color: #f87171; font-size: 17px; font-weight: 850; text-transform: uppercase; margin-bottom: 5px; letter-spacing:.04em;">⚠️ FALLA REPORTADA</div>
                            <div style="color: #ff6b6b; font-size: 27px; line-height: 1.3; font-weight: 900;">{ord_data[7] or 'Sin descripción registrada'}</div>
                        </div>
                        <div style="margin-top: 12px; padding: 11px 14px; background-color: #172554; border: 1px solid #60a5fa; border-radius: 8px; color: #dbeafe;">
                            <div style="color: #93c5fd; font-size: 14px; font-weight: 800; text-transform: uppercase; margin-bottom: 4px;">📝 NOTAS ADICIONALES / CHEQUEO FÍSICO</div>
                            <div style="color: #ffffff; font-size: 17px; line-height: 1.4; font-weight: 600;">{ord_data[12] or 'Sin notas adicionales registradas'}</div>
                        </div>
                    </div>
                """, unsafe_allow_html=True)

                # Zona superior equilibrada: comunicación a la izquierda y evidencias a la derecha.
                comunicacion_col, evidencias_col = st.columns([1, 1], gap="medium")
                with comunicacion_col:
                    st.markdown("##### 💬 Mensaje personalizado al cliente")
                    telefono_personalizado = re.sub(r"\D", "", str(ord_data[3] or ""))
                    if telefono_personalizado:
                        # El cuadro y el botón viven en el mismo componente HTML.
                        # Así el clic lee el texto actual directamente, sin depender
                        # de que Streamlit haya hecho un segundo rerun del diálogo.
                        components.html(
                            f"""
                            <div style="width:100%;margin:0 auto;font-family:Segoe UI,Arial,sans-serif;background:linear-gradient(145deg,#164e63,#0c2e3b);border:2px solid #06b6d4;border-radius:12px;padding:10px 12px 12px;box-sizing:border-box;box-shadow:0 0 0 2px rgba(6,182,212,.16),0 8px 20px rgba(0,0,0,.20);">
                                <label for="novedad-whatsapp" style="display:block;color:#67e8f9;font-weight:900;font-size:14px;margin-bottom:6px;">Escriba la novedad que desea comunicar:</label>
                                <textarea id="novedad-whatsapp" placeholder="Ejemplo: Apreciado cliente, le informamos que ya llegó el repuesto de su equipo y comenzaremos la reparación." style="width:100%;height:100px;box-sizing:border-box;resize:vertical;background:#0c192a;color:#ffffff;border:2px solid #06b6d4;border-radius:10px;padding:10px;font-family:inherit;font-size:14px;line-height:1.35;outline:none;"></textarea>
                                <button type="button" id="enviar-whatsapp-directo" style="display:block;width:100%;box-sizing:border-box;margin-top:9px;background:#16a34a;color:#ffffff;border:2px solid #86efac;border-radius:999px;padding:9px 10px;font-weight:900;font-size:13px;line-height:1.25;white-space:normal;overflow-wrap:anywhere;cursor:pointer;">📤 Enviar al cliente por WhatsApp</button>
                                <div id="aviso-whatsapp" style="display:none;color:#fde68a;font-size:12px;font-weight:700;margin-top:6px;text-align:center;">Escriba el mensaje arriba antes de pulsar el botón.</div>
                            </div>
                            <script>
                            (function() {{
                                const textarea = document.getElementById('novedad-whatsapp');
                                const boton = document.getElementById('enviar-whatsapp-directo');
                                const aviso = document.getElementById('aviso-whatsapp');
                                boton.addEventListener('click', function() {{
                                    const mensaje = textarea.value.trim();
                                    if (!mensaje) {{
                                        aviso.style.display = 'block';
                                        textarea.focus();
                                        return;
                                    }}
                                    aviso.style.display = 'none';
                                    const url = 'https://api.whatsapp.com/send?phone=57{telefono_personalizado}&text=' + encodeURIComponent(mensaje);
                                    window.open(url, '_blank', 'noopener,noreferrer');
                                }});
                            }})();
                            </script>
                            """,
                            height=230,
                        )
                    else:
                        st.warning("Esta orden no tiene un número telefónico válido para WhatsApp.")

                with evidencias_col:
                    st.markdown("##### 📷 Evidencias fotográficas del equipo")
                    ev_action_ver, ev_action_cargar = st.columns(2, gap="small")
                    with ev_action_ver:
                        if st.button("📷 Ver evidencias", key=f"ver_evidencias_{oid}", use_container_width=True):
                            st.session_state[f"mostrar_evidencias_{oid}"] = True
                            # El rerun debe volver a abrir la misma ficha, no regresar a Servicios.
                            st.session_state.ficha_orden_id = int(oid)
                            st.rerun()
                    with ev_action_cargar:
                        if st.button("📤 Cargar evidencia", key=f"cargar_evidencias_{oid}", use_container_width=True):
                            st.session_state[f"mostrar_cargador_evidencias_{oid}"] = True
                            st.session_state.ficha_orden_id = int(oid)
                            st.rerun()

                if st.session_state.get(f"mostrar_evidencias_{oid}", False):
                    conn_ev = obtener_conexion()
                    cur_ev = conn_ev.cursor()
                    cur_ev.execute(
                        "SELECT id, nombre_archivo, contenido, tipo_mime FROM evidencias_orden WHERE orden_id = ? ORDER BY id ASC",
                        (oid,),
                    )
                    evidencias = cur_ev.fetchall()
                    conn_ev.close()

                    if not evidencias:
                        st.info("Esta orden todavía no tiene evidencias fotográficas.")
                    else:
                        st.caption("Marca únicamente las imágenes que deseas descargar y enviar al cliente.")
                        evidencias_seleccionadas = []
                        for evidencia_id, nombre_archivo, contenido, tipo_mime in evidencias:
                            ev_col1, ev_col2 = st.columns([1, 3])
                            with ev_col1:
                                st.image(contenido, width=150)
                            with ev_col2:
                                if st.checkbox(
                                    f"Seleccionar {nombre_archivo}",
                                    key=f"evidencia_sel_{evidencia_id}",
                                ):
                                    evidencias_seleccionadas.append((evidencia_id, nombre_archivo, contenido, tipo_mime))

                        if evidencias_seleccionadas:
                            zip_buffer = io.BytesIO()
                            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
                                for _, nombre_archivo, contenido, _ in evidencias_seleccionadas:
                                    zip_file.writestr(nombre_archivo, contenido)
                            zip_buffer.seek(0)
                            mensaje_evidencias = (
                                f"Apreciado(a) {ord_data[1]}, le compartimos las evidencias fotográficas "
                                f"seleccionadas de su equipo {ord_data[5]} (Orden #{ord_data[0]:04d})."
                            )
                            st.caption("Prepara el envío una sola vez: descarga el ZIP y luego abre WhatsApp sin volver a seleccionar las fotos.")
                            ev_send_1, ev_send_2 = st.columns(2)
                            with ev_send_1:
                                st.download_button(
                                    "📤 1. Descargar ZIP",
                                    data=zip_buffer.getvalue(),
                                    file_name=f"Evidencias_Orden_{ord_data[0]:04d}.zip",
                                    mime="application/zip",
                                    use_container_width=True,
                                    key=f"descargar_evidencias_{oid}",
                                    on_click="ignore",
                                    help="Descarga únicamente las imágenes seleccionadas.",
                                )
                            with ev_send_2:
                                if telefono_personalizado:
                                    url_evidencias = (
                                        f"https://api.whatsapp.com/send?phone=57{telefono_personalizado}"
                                        f"&text={quote(mensaje_evidencias)}"
                                    )
                                    st.link_button(
                                        "💬 2. Abrir WhatsApp",
                                        url_evidencias,
                                        use_container_width=True,
                                        help="Abre el chat con el mensaje preparado.",
                                    )
                                else:
                                    st.warning("La orden no tiene teléfono.")
                        else:
                            st.info("Selecciona al menos una imagen para habilitar el envío.")

                if st.session_state.get(f"mostrar_cargador_evidencias_{oid}", False):
                    fotos_adicionales = st.file_uploader(
                        "Seleccionar nuevas evidencias",
                        type=["jpg", "jpeg", "png", "webp"],
                        accept_multiple_files=True,
                        key=f"fotos_adicionales_{oid}",
                    )
                    if st.button("💾 Guardar nuevas evidencias", key=f"guardar_evidencias_{oid}", use_container_width=True):
                        if fotos_adicionales:
                            conn_add_ev = None
                            evidencias_guardadas = 0
                            try:
                                conn_add_ev = obtener_conexion()
                                cur_add_ev = conn_add_ev.cursor()
                                fecha_ev = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
                                for foto_adicional in fotos_adicionales:
                                    contenido_original = foto_adicional.getvalue()
                                    if not contenido_original:
                                        continue
                                    # Las fotos de teléfonos pueden superar varios MB.
                                    # Se normalizan para evitar errores de commit en Turso.
                                    try:
                                        imagen_ev = Image.open(io.BytesIO(contenido_original))
                                        imagen_ev = imagen_ev.convert("RGB")
                                        imagen_ev.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                                        buffer_ev = io.BytesIO()
                                        imagen_ev.save(buffer_ev, format="JPEG", quality=82, optimize=True)
                                        contenido_adicional = buffer_ev.getvalue()
                                        nombre_ev = f"{Path(foto_adicional.name).stem}.jpg"
                                        tipo_ev = "image/jpeg"
                                    except Exception:
                                        # Si el archivo no puede convertirse, se intenta guardar
                                        # el contenido original para conservar compatibilidad.
                                        contenido_adicional = contenido_original
                                        nombre_ev = foto_adicional.name
                                        tipo_ev = foto_adicional.type or "image/jpeg"
                                    cur_add_ev.execute(
                                        "INSERT INTO evidencias_orden (orden_id, nombre_archivo, contenido, tipo_mime, fecha) VALUES (?, ?, ?, ?, ?)",
                                        (int(oid), nombre_ev, contenido_adicional, tipo_ev, fecha_ev),
                                    )
                                    conn_add_ev.commit()
                                    evidencias_guardadas += 1
                                conn_add_ev.close()
                                st.session_state[f"mostrar_cargador_evidencias_{oid}"] = False
                                # Conservar la ficha abierta después de guardar y refrescar.
                                st.session_state.ficha_orden_id = int(oid)
                                st.success(f"{evidencias_guardadas} evidencia(s) agregada(s) correctamente.")
                                st.rerun()
                            except Exception as error_evidencias:
                                if conn_add_ev is not None:
                                    try:
                                        conn_add_ev.rollback()
                                        conn_add_ev.close()
                                    except Exception:
                                        pass
                                st.error("No se pudieron guardar las evidencias. Intenta con fotos JPG/PNG más pequeñas.")
                                st.caption(f"Detalle técnico: {type(error_evidencias).__name__}")
                        else:
                            st.warning("Selecciona al menos una imagen.")

                st.markdown(f"""
                    <div style="background-color: #162032; padding: 12px; border-radius: 8px; border: 1px solid #1f293d; margin-top: 10px; display: flex; justify-content: space-around; text-align: center;">
                        <div><span style="color: #94a3b8; font-size: 10px;">COSTO TOTAL</span><br><span style="color: #00ffcc; font-size: 18px; font-weight: bold;">${c_tot:,.2f}</span></div>
                        <div><span style="color: #94a3b8; font-size: 10px;">ABONADO</span><br><span style="color: #38bdf8; font-size: 18px; font-weight: bold;">${c_abo:,.2f}</span></div>
                        <div><span style="color: #94a3b8; font-size: 10px;">SALDO PENDIENTE</span><br><span style="color: #facc15; font-size: 18px; font-weight: bold;">${c_pen:,.2f}</span></div>
                    </div>
                """, unsafe_allow_html=True)

                st.markdown("##### 📦 Materiales utilizados en esta reparación")
                conn_mat_ficha = obtener_conexion()
                cur_mat_ficha = conn_mat_ficha.cursor()
                cur_mat_ficha.execute(
                    "SELECT id, codigo, nombre, cantidad, total, venta_ref FROM ventas WHERE orden_id = ? AND tipo_venta = 'MATERIAL REPARACION' ORDER BY id ASC",
                    (oid,),
                )
                materiales_ficha = cur_mat_ficha.fetchall()
                cur_mat_ficha.execute("SELECT id, codigo, nombre, precio_venta, stock FROM productos WHERE stock > 0 ORDER BY nombre ASC")
                productos_ficha = cur_mat_ficha.fetchall()
                conn_mat_ficha.close()

                if materiales_ficha:
                    st.caption("Los valores de los materiales son internos y no aparecen en el recibo del cliente.")
                    for material_id_venta, codigo_material, nombre_material, cantidad_material, total_material, _ in materiales_ficha:
                        mat_fila_1, mat_fila_2, mat_fila_3 = st.columns([4, 1, 1])
                        with mat_fila_1:
                            st.write(f"{codigo_material or 'SIN CÓDIGO'} — {nombre_material}")
                        with mat_fila_2:
                            st.write(f"Cantidad: {int(cantidad_material or 0)}")
                        with mat_fila_3:
                            if st.button("↩️ Devolver", key=f"devolver_material_{material_id_venta}", use_container_width=True):
                                conn_dev = obtener_conexion()
                                cur_dev = conn_dev.cursor()
                                cur_dev.execute("UPDATE productos SET stock = stock + ? WHERE codigo = ?", (int(cantidad_material or 0), codigo_material))
                                cur_dev.execute("DELETE FROM ventas WHERE id = ?", (material_id_venta,))
                                conn_dev.commit()
                                conn_dev.close()
                                st.success(f"{nombre_material} devuelto al inventario.")
                                st.rerun()
                else:
                    st.info("Esta orden todavía no tiene materiales registrados.")

                opciones_materiales_ficha = {"-- Seleccionar producto --": None}
                for producto_ficha in productos_ficha:
                    producto_id_f, codigo_f, nombre_f, precio_f, stock_f = producto_ficha
                    opciones_materiales_ficha[
                        f"{codigo_f or 'SIN CÓDIGO'} — {nombre_f} (${float(precio_f or 0):,.2f}, stock: {int(stock_f or 0)})"
                    ] = producto_ficha
                agregar_col1, agregar_col2, agregar_col3 = st.columns([3, 1, 1])
                with agregar_col1:
                    producto_ficha_seleccionado = st.selectbox(
                        "Agregar material adicional",
                        options=list(opciones_materiales_ficha.keys()),
                        key=f"producto_adicional_ficha_{oid}",
                    )
                producto_ficha_actual = opciones_materiales_ficha.get(producto_ficha_seleccionado)
                stock_ficha_actual = int(producto_ficha_actual[4] or 0) if producto_ficha_actual else 1
                with agregar_col2:
                    cantidad_ficha_adicional = st.number_input(
                        "Cantidad",
                        min_value=1,
                        max_value=max(stock_ficha_actual, 1),
                        value=1,
                        step=1,
                        key=f"cantidad_adicional_ficha_{oid}",
                    )
                with agregar_col3:
                    st.markdown("<br>", unsafe_allow_html=True)
                    if st.button("➕ Agregar materiales", key=f"agregar_material_ficha_{oid}", use_container_width=True):
                        if producto_ficha_actual:
                            producto_id_f, codigo_f, nombre_f, precio_f, stock_f = producto_ficha_actual
                            if int(cantidad_ficha_adicional) > int(stock_f or 0):
                                st.error(f"Stock insuficiente. Disponible: {int(stock_f or 0)}.")
                            else:
                                conn_add_mat = obtener_conexion()
                                cur_add_mat = conn_add_mat.cursor()
                                cur_add_mat.execute(
                                    "SELECT venta_ref FROM ventas WHERE orden_id = ? AND tipo_venta = 'MATERIAL REPARACION' LIMIT 1",
                                    (oid,),
                                )
                                fila_ref = cur_add_mat.fetchone()
                                referencia_material_ficha = fila_ref[0] if fila_ref and fila_ref[0] else f"ORDEN-{oid:04d}"
                                fecha_material_ficha = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
                                cur_add_mat.execute(
                                    "UPDATE productos SET stock = stock - ? WHERE id = ? AND stock >= ?",
                                    (int(cantidad_ficha_adicional), producto_id_f, int(cantidad_ficha_adicional)),
                                )
                                cur_add_mat.execute(
                                    "INSERT INTO ventas (codigo, nombre, cantidad, total, imei1, imei2, prestamo, notas, fecha, cliente, cedula, telefono, venta_ref, recibido, vuelto, orden_id, tipo_venta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                    (
                                        codigo_f,
                                        nombre_f,
                                        int(cantidad_ficha_adicional),
                                        int(cantidad_ficha_adicional) * float(precio_f or 0),
                                        ord_data[6] or "",
                                        "",
                                        0,
                                        f"Material adicional utilizado en Orden #{oid:04d}",
                                        fecha_material_ficha,
                                        ord_data[1] or "CONSUMIDOR FINAL",
                                        ord_data[2] or "N/A",
                                        ord_data[3] or "N/A",
                                        referencia_material_ficha,
                                        0.0,
                                        0.0,
                                        oid,
                                        "MATERIAL REPARACION",
                                    ),
                                )
                                conn_add_mat.commit()
                                conn_add_mat.close()
                                st.success(f"{nombre_f} agregado a la orden y descontado del inventario.")
                                st.rerun()
                        else:
                            st.warning("Selecciona un producto del inventario.")

                st.markdown("##### 📝 Actualizar datos del servicio")
                edit_col1, edit_col2 = st.columns(2)
                with edit_col1:
                    nuevo_nombre_cliente_edit = st.text_input(
                        "Nombre del cliente",
                        value=str(ord_data[1] or ""),
                        placeholder="Nombre completo del cliente",
                        key=f"edit_nombre_cliente_{oid}",
                    )
                    nueva_cedula_cliente_edit = st.text_input(
                        "Cédula / NIT del cliente",
                        value=str(ord_data[2] or ""),
                        placeholder="Déjala vacía si el cliente no tiene cédula",
                        key=f"edit_cedula_cliente_{oid}",
                    )
                    nueva_falla_edit = st.text_area(
                        "Falla reportada / diagnóstico actualizado",
                        value=str(ord_data[7] or ""),
                        height=100,
                        key=f"edit_falla_{oid}",
                    )
                    nueva_novedad_edit = st.text_area(
                        "Agregar nueva falla o novedad (opcional)",
                        value="",
                        placeholder="Ejemplo: También presenta daño en el altavoz.",
                        height=80,
                        key=f"edit_novedad_{oid}",
                    )
                    nuevas_notas_edit = st.text_area(
                        "Notas adicionales / Chequeo físico",
                        value=str(ord_data[12] or ""),
                        placeholder="Ejemplo: Equipo ingresa con rayones en la tapa y pantalla partida.",
                        height=110,
                        key=f"edit_notas_{oid}",
                    )

                    # La secuencia queda debajo de las notas, en la misma
                    # columna izquierda, sin dejar una fila vacía a su lado.
                    patron_guardado_bd = str(ord_data[11] or "")

                    # Reutiliza la misma cuadrícula interactiva y la misma
                    # precisión de la captura inicial de la orden.
                    patron_edit_key = f"patron_edit_secuencia_{oid}"
                    patron_edit_cargado_key = f"patron_edit_cargado_{oid}"
                    patron_edit_reset_key = f"patron_edit_reset_{oid}"
                    es_pin_guardado = patron_guardado_bd.startswith("PIN:")
                    es_patron_guardado = patron_guardado_bd.startswith("PATRON:")
                    valor_pin_guardado = seguridad_visible(patron_guardado_bd) if es_pin_guardado else ""
                    valor_patron_guardado = (
                        seguridad_visible(patron_guardado_bd)
                        if es_patron_guardado
                        else patron_guardado_bd
                    )
                    patron_inicial_edit = (
                        ""
                        if es_pin_guardado
                        else "".join(c for c in valor_patron_guardado if c in "123456789")
                    )
                    if st.session_state.get(patron_edit_cargado_key) != patron_inicial_edit:
                        st.session_state[patron_edit_key] = patron_inicial_edit
                        st.session_state[patron_edit_cargado_key] = patron_inicial_edit
                    if patron_edit_key not in st.session_state:
                        st.session_state[patron_edit_key] = patron_inicial_edit
                    if patron_edit_reset_key not in st.session_state:
                        st.session_state[patron_edit_reset_key] = 0

                    st.markdown(
                        "<div style='color:#ffd166;font-size:1.05rem;font-weight:900;margin:4px 0 6px;'>"
                        "Secuencia del Patrón / PIN</div>",
                        unsafe_allow_html=True,
                    )
                    st.caption("Dibuja nuevamente sobre la cuadrícula para modificar el patrón.")
                    pin_edit_key = f"pin_contrasena_edit_{oid}"
                    pin_edit_cargado_key = f"pin_contrasena_cargado_{oid}"
                    # Los valores marcados como PIN/contraseña se muestran aquí;
                    # solo las secuencias de patrón se cargan en la cuadrícula.
                    valor_pin_inicial = (
                        valor_pin_guardado
                        if es_pin_guardado
                        else ""
                        if es_patron_guardado
                        else (
                            patron_guardado_bd
                            if patron_guardado_bd and (
                                any(c not in "123456789" for c in patron_guardado_bd)
                                or len(patron_guardado_bd) < 3
                            )
                            else ""
                        )
                    )
                    if st.session_state.get(pin_edit_cargado_key) != valor_pin_inicial:
                        st.session_state[pin_edit_key] = valor_pin_inicial
                        st.session_state[pin_edit_cargado_key] = valor_pin_inicial
                    if es_pin_guardado and not st.session_state.get(pin_edit_key):
                        # El valor guardado tiene prioridad sobre un estado vacío
                        # que pueda devolver el widget después de un rerun.
                        st.session_state[pin_edit_key] = valor_pin_guardado
                    pin_contrasena_edit = st.text_input(
                        "PIN o contraseña (si no usa patrón)",
                        placeholder="Ejemplo: 2580 o contraseña del equipo",
                        key=pin_edit_key,
                        help="Escriba aquí el PIN o contraseña para reemplazar el patrón al guardar.",
                    )
                    patron_dibujado_edit = pattern_drawer_component(
                        sequence=st.session_state[patron_edit_key],
                        reset_token=st.session_state[patron_edit_reset_key],
                        key=f"pattern_edit_{oid}_{st.session_state[patron_edit_reset_key]}",
                    )
                    if patron_dibujado_edit is None:
                        nuevo_patron_edit = st.session_state[patron_edit_key]
                    else:
                        nuevo_patron_edit = "".join(
                            c for c in str(patron_dibujado_edit) if c in "123456789"
                        )
                        st.session_state[patron_edit_key] = nuevo_patron_edit
                    st.caption(f"Secuencia actual: {nuevo_patron_edit or '—'}")
                    pin_escrito_edit = pin_contrasena_edit.strip()
                    seguridad_original_edit = patron_guardado_bd.strip()
                    original_es_textual_legacy = bool(
                        seguridad_original_edit
                        and not es_pin_guardado
                        and not es_patron_guardado
                        and any(c not in "123456789" for c in seguridad_original_edit)
                    )
                    patron_no_cambio = nuevo_patron_edit == patron_inicial_edit
                    if pin_escrito_edit:
                        seguridad_final_edit = f"PIN:{pin_escrito_edit}"
                    elif seguridad_original_edit and patron_no_cambio:
                        # Protección general: si ya había PIN/contraseña o
                        # patrón guardado y no se modificó la cuadrícula,
                        # conservar exactamente el valor original.
                        seguridad_final_edit = seguridad_original_edit
                    elif nuevo_patron_edit:
                        seguridad_final_edit = f"PATRON:{nuevo_patron_edit}"
                    else:
                        seguridad_final_edit = ""
                    st.caption("Al guardar, se usará el PIN/contraseña si está escrito; de lo contrario, se guardará el patrón.")
                    if st.button("🧹 Limpiar patrón", key=f"limpiar_patron_edit_{oid}", use_container_width=True):
                        st.session_state[patron_edit_key] = ""
                        st.session_state[patron_edit_reset_key] += 1
                        st.session_state.ficha_orden_id = int(oid)
                        st.rerun()
                    
                with edit_col2:
                    nuevo_costo_edit = st.number_input(
                        "Costo total actualizado ($)",
                        min_value=0.0,
                        value=float(ord_data[8] or 0.0),
                        step=5000.0,
                        key=f"edit_costo_{oid}",
                    )
                    nuevo_telefono_edit = st.text_input(
                        "Número de contacto / WhatsApp",
                        value=str(ord_data[3] or ""),
                        placeholder="Ej: 3001234567",
                        key=f"edit_telefono_{oid}",
                    )

                    # Estos controles quedan debajo del teléfono, sin depender
                    # de la altura de la cuadrícula del patrón.
                    st.markdown("##### ⚙️ Estado y abono")
                    estados_pos = ["PENDIENTE", "EN REVISIÓN", "REPARADO", "ENTREGADO", "GARANTÍA", "SIN SOLUCIÓN", "SIN SOLUCIÓN - ENTREGADO", "ESPERANDO REPUESTO"]
                    est_actual_idx = estados_pos.index(ord_data[10]) if ord_data[10] in estados_pos else 0
                    nuevo_estado_edit = st.selectbox(
                        "Estado Actual",
                        options=estados_pos,
                        index=est_actual_idx,
                        key=f"edit_est_{oid}",
                        format_func=formatear_estado_selector,
                    )
                    st.markdown(
                        etiqueta_estado_html(nuevo_estado_edit, "Estado seleccionado: "),
                        unsafe_allow_html=True,
                    )
                    nuevo_abono_suma = st.number_input("Sumar Nuevo Abono ($)", min_value=0.0, step=5000.0, key=f"sum_abo_{oid}")
                    firma_bd_url = ord_data[14] if len(ord_data) > 14 and ord_data[14] else ""
                    if firma_bd_url and str(firma_bd_url).startswith('data:image'):
                        st.markdown("##### ✍️ Firma Registrada:")
                        st.image(firma_bd_url, width=220)

                def renderizar_patron_imagen(secuencia_str, tamano=240):
                    secuencia = "".join(c for c in str(secuencia_str or "") if c in "123456789")
                    imagen = Image.new("RGB", (tamano, tamano), "#0b132b")
                    dibujo = ImageDraw.Draw(imagen)
                    puntos = {
                        "1": (50, 50), "2": (120, 50), "3": (190, 50),
                        "4": (50, 120), "5": (120, 120), "6": (190, 120),
                        "7": (50, 190), "8": (120, 190), "9": (190, 190)
                    }
                    escala = tamano / 240
                    puntos = {k: (int(x * escala), int(y * escala)) for k, (x, y) in puntos.items()}
                    radio = max(12, int(18 * escala))
                    grosor = max(2, int(5 * escala))
                    colores_puntos = {
                        "1": "#ef4444", "2": "#f97316", "3": "#facc15",
                        "4": "#22c55e", "5": "#14b8a6", "6": "#06b6d4",
                        "7": "#3b82f6", "8": "#8b5cf6", "9": "#ec4899",
                    }

                    if len(secuencia) > 1:
                        dibujo.line(
                            [puntos[d] for d in secuencia],
                            fill="#38bdf8",
                            width=grosor,
                            joint="curve"
                        )

                    try:
                        fuente = ImageFont.truetype("DejaVuSans-Bold.ttf", max(12, int(14 * escala)))
                    except Exception:
                        fuente = ImageFont.load_default()

                    for numero, (x, y) in puntos.items():
                        activo = numero in secuencia
                        color_punto = colores_puntos.get(numero, "#38bdf8")
                        dibujo.ellipse(
                            (x - radio, y - radio, x + radio, y + radio),
                            fill=color_punto if activo else "#162032",
                            outline=color_punto if activo else "#475569",
                            width=max(2, int(3 * escala))
                        )
                        caja = dibujo.textbbox((0, 0), numero, font=fuente)
                        dibujo.text(
                            (x - (caja[2] - caja[0]) / 2, y - (caja[3] - caja[1]) / 2 - 1),
                            numero,
                            fill="#000000" if activo else "#94a3b8",
                            font=fuente
                        )
                    return imagen

                col_btn_f1, col_btn_f2 = st.columns(2)
                with col_btn_f1:
                    if st.button("💾 Guardar Cambios de Ficha", use_container_width=True):
                        try:
                            conn = obtener_conexion()
                            cursor = conn.cursor()
                            total_final_abono = c_abo + nuevo_abono_suma
                            puntos_liquidacion_entrega = 0.0
                            estado_anterior_orden = str(ord_data[10] or "").strip().upper()
                            estado_para_guardar = (
                                "SIN SOLUCIÓN - ENTREGADO"
                                if nuevo_estado_edit == "ENTREGADO" and estado_anterior_orden == "SIN SOLUCIÓN"
                                else nuevo_estado_edit
                            )
                            if nuevo_estado_edit == "ENTREGADO" and estado_anterior_orden == "REPARADO":
                                # Al entregar el equipo se considera cancelado el saldo
                                # restante, aunque no se registre como abono manual.
                                # Los equipos sin reparación no generan esta bonificación.
                                puntos_liquidacion_entrega = max(
                                    float(nuevo_costo_edit) - c_abo - nuevo_abono_suma,
                                    0.0,
                                )
                                total_final_abono = max(float(nuevo_costo_edit), total_final_abono)
                            falla_final = nueva_falla_edit.strip()
                            if nueva_novedad_edit.strip():
                                fecha_novedad = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M")
                                falla_final = (
                                    f"{falla_final}\n\n[Novedad {fecha_novedad}] "
                                    f"{nueva_novedad_edit.strip()}"
                                ).strip()
                            cursor.execute(
                                "UPDATE ordenes_servicio SET cliente=?, cedula=?, falla=?, costo=?, telefono=?, detalles_chequeo=?, pin_patron=?, estado=?, abono=? WHERE id=?",
                                (
                                    nuevo_nombre_cliente_edit.strip(),
                                    nueva_cedula_cliente_edit.strip(),
                                    falla_final,
                                    float(nuevo_costo_edit),
                                    nuevo_telefono_edit.strip(),
                                    nuevas_notas_edit.strip(),
                                    seguridad_final_edit,
                                    estado_para_guardar,
                                    total_final_abono,
                                    oid,
                                ),
                            )
                            if (
                                nuevo_estado_edit == "ENTREGADO"
                                and estado_anterior_orden == "REPARADO"
                                and puntos_liquidacion_entrega > 0
                            ):
                                registrar_puntos(
                                    conn,
                                    nueva_cedula_cliente_edit.strip(),
                                    nuevo_nombre_cliente_edit.strip(),
                                    nuevo_telefono_edit,
                                    puntos_liquidacion_entrega,
                                    "ORDEN_LIQUIDACION",
                                    f"{oid}-LIQUIDACION",
                                    f"Saldo liquidado al entregar la Orden #{oid:04d}",
                                )
                            if nuevo_abono_suma > 0:
                                referencia_abono = f"{oid}-ABONO-{obtener_tiempo_colombia().strftime('%Y%m%d%H%M%S%f')}"
                                registrar_puntos(
                                    conn,
                                    nueva_cedula_cliente_edit.strip(),
                                    nuevo_nombre_cliente_edit.strip(),
                                    nuevo_telefono_edit,
                                    nuevo_abono_suma,
                                    "ORDEN_ABONO",
                                    referencia_abono,
                                    f"Abono adicional de la Orden #{oid:04d}",
                                )
                            conn.commit()
                            conn.close()
                            # Preparar automáticamente el mensaje según el estado.
                            # WhatsApp requiere una acción del navegador para enviarlo;
                            # por eso se abre con el texto listo para confirmar.
                            mensajes_estado = {
                                "REPARADO": (
                                    f"Apreciado(a) {ord_data[1]}, le informamos que su equipo "
                                    f"{ord_data[5]} (Orden #{oid:04d}) fue reparado y está listo "
                                    "para ser recogido. Gracias por confiar en nosotros."
                                ),
                                "SIN SOLUCIÓN": (
                                    f"Apreciado(a) {ord_data[1]}, después de la revisión técnica le "
                                    f"informamos que su equipo {ord_data[5]} (Orden #{oid:04d}) no "
                                    "pudo ser reparado. Puede acercarse a nuestro establecimiento "
                                    "para recibir más información y retirarlo."
                                ),
                                "ESPERANDO REPUESTO": (
                                    f"Apreciado(a) {ord_data[1]}, le informamos que su equipo "
                                    f"{ord_data[5]} (Orden #{oid:04d}) se encuentra a la espera de "
                                    "un repuesto necesario para continuar con la reparación. "
                                    "Le avisaremos cuando tengamos novedades. Gracias por su comprensión."
                                ),
                                "SIN SOLUCIÓN - ENTREGADO": (
                                    f"Apreciado(a) {ord_data[1]}, confirmamos que su equipo "
                                    f"{ord_data[5]} (Orden #{oid:04d}) fue entregado sin reparación, "
                                    "porque no se encontró una solución técnica. Gracias por preferirnos."
                                ),
                                "ENTREGADO": (
                                    f"Apreciado(a) {ord_data[1]}, confirmamos que su equipo "
                                    f"{ord_data[5]} (Orden #{oid:04d}) fue entregado correctamente. "
                                    "Gracias por preferirnos."
                                ),
                            }
                            mensaje_estado = mensajes_estado.get(estado_para_guardar)
                            telefono_cliente = re.sub(r"\D", "", str(nuevo_telefono_edit or ""))
                            # Mantener la ficha abierta para confirmar visualmente
                            # que el PIN, contraseña o patrón quedó guardado.
                            st.session_state.ficha_orden_id = int(oid)

                            if mensaje_estado and telefono_cliente:
                                st.session_state.whatsapp_pendiente = (
                                    f"https://api.whatsapp.com/send?phone=57{telefono_cliente}"
                                    f"&text={quote(mensaje_estado)}"
                                )
                            else:
                                st.session_state.whatsapp_pendiente = None

                            st.session_state.mensaje_actualizacion = (
                                "¡Ficha actualizada correctamente!"
                                if not mensaje_estado
                                else f"¡Estado actualizado a {estado_para_guardar}!"
                            )
                            st.rerun()
                        except Exception as ex:
                            st.error(f"Error al actualizar: {ex}")

                with col_btn_f2:
                    if st.button("🖨️ Imprimir Copia", type="primary", use_container_width=True, key=f"btn_imprimir_copia_{oid}"):
                        fecha_copia = obtener_tiempo_colombia().strftime("%Y-%m-%d %H:%M:%S")
                        saldo_copia = c_tot - c_abo
                        logo_copia_base64 = ""
                        if cfg['logo_path'] and os.path.exists(cfg['logo_path']):
                            try:
                                with open(cfg['logo_path'], "rb") as archivo_logo:
                                    logo_copia_base64 = base64.b64encode(archivo_logo.read()).decode("utf-8")
                            except Exception:
                                logo_copia_base64 = ""
                        logo_copia_html = (
                            f'<div style="text-align: center; margin: 0; padding: 0; line-height: 0;"><img src="data:image/png;base64,{logo_copia_base64}" style="width: 55px; height: 55px; object-fit: contain; display: block; margin: 0 auto;" /></div>'
                            if logo_copia_base64 else ""
                        )
                        fecha_ingreso_copia = str(ord_data[13] or "").replace("T", " ")[:16]
                        fecha_impresion_copia = str(fecha_copia)[:16]
                        puntos_orden_copia = obtener_puntos_cliente(ord_data[2], ord_data[1])
                        ticket_copia_cliente = f"""
==========================================
   {cfg['empresa']}
  {cfg['propietario']}
 NIT/CC: {cfg['nit']}
        {cfg['direccion']}
        Cel: {cfg['telefono']}
==========================================
 ORDEN DE SERVICIO N°: {oid:04d}
 FECHA INGRESO: {fecha_ingreso_copia}
 FECHA COPIA:   {fecha_impresion_copia}
------------------------------------------
 CLIENTE: {ord_data[1]}
 CÉDULA: {ord_data[2]}
 TELÉFONO: {ord_data[3]}
 EQUIPO: {ord_data[5]}
 IMEI: {ord_data[6]}
 FALLA: {ord_data[7]}
 NOTAS: {ord_data[12]}
------------------------------------------
 COSTO TOTAL: ${c_tot:,.2f}
 TOTAL ABONADO: ${c_abo:,.2f}
 SALDO PENDIENTE: ${saldo_copia:,.2f}
 ESTADO ACTUAL: {nuevo_estado_edit}
 PUNTOS ACUMULADOS: {puntos_orden_copia}
==========================================
{cfg['garantia_taller']}
------------------------------------------
 COPIA PARA EL CLIENTE
 ¡GRACIAS POR PREFERIRNOS!
""".strip()
                        ticket_copia_cliente = ajustar_lineas_ticket(ticket_copia_cliente)
                        
                        firma_bd_url = ord_data[14] if len(ord_data) > 14 and ord_data[14] else ""
                        firma_html = ""
                        if firma_bd_url and str(firma_bd_url).startswith('data:image'):
                            firma_html = f'<div style="margin: 0; padding: 0; line-height: 0.95; text-align: center;"><p style="font-size: 10px; margin: 0 0 2px 0;">Firma del Cliente:</p><img src="{firma_bd_url}" style="max-width: 130px; max-height: 14mm; height: auto; display: inline-block; border-bottom: 1px solid #000;" /></div>'
                        else:
                            firma_html = '<div style="margin: 0; padding: 0; line-height: 0.95; text-align: center; font-size: 10px;">Firma del Cliente:<br><span style="display: inline-block; width: 62mm; border-bottom: 1px solid #000; height: 4mm;"></span><br>Firma manual</div>'

                        cierre_html = ""

                        components.html(f"""
                            <html lang="es">
                            <head>
                            <meta charset="utf-8">
                            <meta name="viewport" content="width=80mm, initial-scale=1, maximum-scale=1, user-scalable=no">
                            <style>
								@page {{
									size: 80mm 175mm;
                                    margin: 0;
                                }}
                                html, body {{
                                    margin: 0;
                                    padding: 0;
									width: 80mm !important;
                                    background-color: #ffffff;
                                    height: auto !important;
                                    overflow-x: hidden;
                                    -webkit-text-size-adjust: 100%;
                                    text-size-adjust: 100%;
                                    display: block !important;
                                    position: relative;
                                    top: 0;
                                    height: auto !important;
                                    min-height: 0 !important;
                                }}
                                @media print {{
                                    html, body {{ height: fit-content !important; min-height: 0 !important; }}
                                }}
                                .print-wrapper {{
									width: 74mm;
									max-width: 74mm;
                                    margin: 0 auto;
                                    text-align: center;
                                    height: auto !important;
									padding: 0; display: block;
                                }}
                                .ticket-container {{
                                    text-align: left;
                                    font-family: 'Courier New', Courier, monospace;
									font-size: 3.2mm;
									line-height: 1.18;
                                    font-weight: bold;
                                    color: #000000;
                                    white-space: pre-wrap;
                                    overflow-wrap: anywhere;
                                    word-break: normal;
                                    display: block;
									width: 76mm;
									max-width: 74mm;
									overflow: visible;
                                    box-sizing: border-box;
                                    letter-spacing: 0;
                                    margin: 0;
                                }}
                            </style>
                            <script>
                                function imprimirReciboTermico() {{
                                    setTimeout(function() {{ window.print(); }}, 150);
                                }}
                            </script>
                            </head>
                            <body onload="imprimirReciboTermico()">
                                <div class="print-wrapper">
                                    {logo_copia_html}
                                    <div class="ticket-container">{ticket_copia_cliente}</div>
                                    {firma_html}
									
                                </div>
                            </body>
                            </html>
                        """, height=0)


        # Consumir el ID una sola vez. Así, al cerrar el diálogo, una ejecución
        # posterior del fragmento automático no vuelve a abrir la misma ficha.
        ficha_a_mostrar = st.session_state.pop("ficha_orden_id", None)
        if ficha_a_mostrar:
            mostrar_ficha_modal(ficha_a_mostrar)
        st.markdown('</div>', unsafe_allow_html=True)

# =========================================================
# ⚙️ PESTAÑA: CONFIGURACIÓN
# =========================================================
if st.session_state.modulo_principal_activo == "configuracion":
    st.markdown('<div class="jd-card">', unsafe_allow_html=True)
    st.subheader("⚙️ Configuración del Negocio")
    
    st.markdown('<div class="jd-card-inner">', unsafe_allow_html=True)
    st.markdown("##### 🏢 Identificación del sistema")
    st.info("**Creado por JADITHCELL COMUNICACIONES**")
    st.markdown('</div>', unsafe_allow_html=True)

    c_empresa = st.text_input("Nombre de la Empresa", value=cfg['empresa'], key="cfg_emp")
    c_prop = st.text_input("Propietario", value=cfg['propietario'], key="cfg_prop")
    c_nit = st.text_input("NIT / CC", value=cfg['nit'], key="cfg_nit")
    c_dir = st.text_input("Dirección", value=cfg['direccion'], key="cfg_dir")
    c_tel = st.text_input("Número Telefónico", value=cfg['telefono'], key="cfg_tel")
    c_gar = st.text_input("Garantía (Ventas)", value=cfg['garantia'], key="cfg_gar")
    c_gart = st.text_input("Garantía (Taller)", value=cfg['garantia_taller'], key="cfg_gart")

    modo_t_val = st.checkbox("🛠️ Habilitar Módulo de Órdenes de Servicio (Taller)", value=True if cfg['modo_taller'] == 1 else False, key="cfg_modo_taller_chk")

    st.markdown("##### 🖼️ Logotipo del Negocio (Formato PNG)")
    logo_subido = st.file_uploader("Subir logotipo en PNG", type=["png", "jpg"], key="cfg_logo_uploader")
    
    logo_path_final = cfg['logo_path']
    if logo_subido is not None:
        os.makedirs("assets", exist_ok=True)
        logo_path_final = os.path.join("assets", "logo_negocio.png")
        with open(logo_path_final, "wb") as f:
            f.write(logo_subido.getbuffer())
        st.success("¡Logotipo cargado y guardado con éxito!")

    if st.button("💾 Guardar Configuración", key="cfg_btn_save"):
        val_taller_int = 1 if modo_t_val else 0
        conn = obtener_conexion()
        cursor = conn.cursor()
        cursor.execute("UPDATE configuracion SET nombre_empresa=?, propietario=?, nit=?, direccion=?, telefono=?, garantia_dias=?, garantia_taller=?, logo_path=?, modo_taller=? WHERE id=1",
                       (c_empresa, c_prop, c_nit, c_dir, c_tel, c_gar, c_gart, logo_path_final, val_taller_int))
        conn.commit()
        conn.close()
        st.success("Configuración guardada correctamente. Actualizando interfaz...")
        st.rerun()

    st.markdown("---")
    st.markdown("##### 🛡️ Mantenimiento y Seguridad (Respaldos en la Nube)")
    
    col_resp1, col_resp2 = st.columns(2)
    with col_resp1:
        if os.path.exists("jadithcell_comunicaciones.db"):
            with open("jadithcell_comunicaciones.db", "rb") as f:
                db_bytes = f.read()
            fecha_b = obtener_tiempo_colombia().strftime("%Y%m%d_%H%M%S")
            st.download_button(
                label="📥 Descargar Respaldo Directo (.db)",
                data=db_bytes,
                file_name=f"backup_jadithcell_{fecha_b}.db",
                mime="application/octet-stream",
                use_container_width=True
            )
        else:
            st.warning("No se encontró la base de datos.")

    with col_resp2:
        if st.button("💾 Guardar Respaldo en Servidor Cloud", use_container_width=True):
            os.makedirs("backups", exist_ok=True)
            fecha_b = obtener_tiempo_colombia().strftime("%Y%m%d_%H%M%S")
            backup_name = os.path.join("backups", f"backup_jadithcell_{fecha_b}.db")
            try:
                shutil.copyfile("jadithcell_comunicaciones.db", backup_name)
                st.success("¡Respaldo interno creado en backups/!")
            except Exception as e:
                st.error(f"Error: {e}")

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("##### 🔄 Restaurar Sistema desde Archivo de Respaldo (.db)")
    archivo_respaldo_subido = st.file_uploader("Elige un archivo de base de datos desde cualquier ubicación de tu equipo (.db)", type=["db"], key="uploader_restaurar_db")
    
    if archivo_respaldo_subido is not None:
        if st.button("⚠️ Confirmar y Restaurar Base de Datos", type="primary"):
            try:
                with open("jadithcell_comunicaciones.db", "wb") as f:
                    f.write(archivo_respaldo_subido.getbuffer())
                st.success("¡Base de datos restaurada con éxito! Recargando sistema...")
                st.rerun()
            except Exception as ex:
                st.error(f"Error al restaurar el respaldo: {ex}")

    st.markdown("---")
    st.markdown("##### ⚠️ ZONA DE PELIGRO")
    
    if st.button("🗑️ Eliminar Todo el Inventario", key="btn_trigger_del"):
        st.session_state.confirmar_borrado_inv = True

    if st.session_state.confirmar_borrado_inv:
        st.warning("Estás a punto de borrar todo el inventario actual. Inserta la contraseña maestra para confirmar:")
        pass_ingresada = st.text_input("Contraseña maestra:", type="password", key="pass_del_inv")
        
        c_d1, c_d2 = st.columns(2)
        with c_d1:
            if st.button("Confirmar Borrado Total", key="btn_confirm_del"):
                if pass_ingresada == "JADITHCELL COMUNICACIONES":
                    try:
                        conn = obtener_conexion()
                        cursor = conn.cursor()
                        cursor.execute("DELETE FROM productos")
                        conn.commit()
                        conn.close()
                        st.session_state.confirmar_borrado_inv = False
                        st.success("¡Inventario eliminado correctamente! Ya puedes cargar tu archivo Excel limpio.")
                        st.rerun()
                    except Exception as ex:
                        st.error(f"Error al borrar inventario: {ex}")
                else:
                    st.error("Contraseña incorrecta.")
        with c_d2:
            if st.button("Cancelar", key="btn_cancel_del"):
                st.session_state.confirmar_borrado_inv = False
                st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)

# --- BARRA INFERIOR/ESTADO ---
st.markdown('<div class="status-bar">🏢 Creado por JADITHCELL COMUNICACIONES</div>', unsafe_allow_html=True)
