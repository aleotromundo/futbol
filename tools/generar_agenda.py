"""Genera index.html y agenda.html (identicos) con la agenda estatica del dia.

Uso:  python tools/generar_agenda.py
La pagina generada ademas consulta la agenda EN VIVO cada 30-45 s
(https://api.wqxag.com/diaries.json, igual que el sitio original),
por lo que se actualiza sola al dia siguiente y cada dia.
Este script deja el respaldo estatico actualizado para quien abre
la pagina sin conexion o si la consulta en vivo falla.
Tambien lo ejecuta GitHub Actions 4 veces por dia (ver
.github/workflows/actualizar-agenda.yml).
"""
import json
import time
import urllib.request
from pathlib import Path

AGENDA_URL = "https://api.wqxag.com/diaries.json"
IMG_URL = "https://img.wqxag.com"
ORIGIN = "https://futbollibrehoy.org"
ROOT = Path(__file__).resolve().parent.parent
ICON = "https://img.icons8.com/?size=10&id=59862&format=png&color=000000"


def fetch_data():
    last = None
    for intento in range(3):
        try:
            req = urllib.request.Request(
                AGENDA_URL,
                headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"},
            )
            return json.loads(urllib.request.urlopen(req, timeout=20).read())
        except Exception as e:  # noqa: BLE001 - se reintenta y luego se propaga
            last = e
            time.sleep(2 * (intento + 1))
    raise last


def esc(v):
    if v is None:
        return ""
    s = str(v)
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#039;")
    )


def attrs(item):
    return (item or {}).get("attributes") or item or {}


def get_embeds(a):
    e = a.get("embeds")
    if isinstance(e, dict) and isinstance(e.get("data"), list):
        return e["data"]
    if isinstance(e, list):
        return e
    return []


def get_hour(a):
    return a.get("diary_hour") or a.get("hour") or a.get("hora") or ""


def get_desc(a):
    return (
        a.get("diary_description")
        or a.get("description")
        or a.get("title")
        or a.get("nombre")
        or "Evento deportivo"
    )


def complete_img(url):
    if not url:
        return IMG_URL + "/uploads/sin_imagen_d36205f0e8.png"
    if url.startswith("https://") or url.startswith("http://"):
        return url
    return IMG_URL + (url if url.startswith("/") else "/" + url)


def dig(obj, *keys):
    cur = obj
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def get_country_img(a):
    default = IMG_URL + "/uploads/sin_imagen_d36205f0e8.png"
    c = a.get("country")
    if not c:
        return default
    paths = [
        ("data", "attributes", "image", "data", "attributes", "url"),
        ("data", "attributes", "image", "url"),
        ("attributes", "image", "data", "attributes", "url"),
        ("attributes", "image", "url"),
        ("image", "data", "attributes", "url"),
        ("image", "url"),
        ("data", "image", "url"),
    ]
    for p in paths:
        u = dig(c, *p)
        if isinstance(u, str) and u:
            return complete_img(u)
    return default


SCRIPT_JS = r"""
(function () {
  var AGENDA_URL = "https://api.wqxag.com/diaries.json";
  var IMG_URL = "https://img.wqxag.com";
  var REFRESH_MIN_MS = 30000;
  var REFRESH_RANDOM_MS = 15000;
  var CACHE_FRESH_MS = 30000;
  var REQUEST_TIMEOUT_MS = 10000;

  var solicitudEnCurso = null;
  var ultimoContenido = "";
  var ultimaActualizacion = 0;
  var temporizadorAgenda = null;

  function obtenerAtributos(item) {
    if (!item) return {};
    return item.attributes || item;
  }

  function obtenerEmbeds(atributos) {
    if (!atributos || !atributos.embeds) return [];
    if (Array.isArray(atributos.embeds.data)) return atributos.embeds.data;
    if (Array.isArray(atributos.embeds)) return atributos.embeds;
    return [];
  }

  function completarUrlImagen(url) {
    if (!url) return IMG_URL + "/uploads/sin_imagen_d36205f0e8.png";
    if (url.indexOf("https://") === 0 || url.indexOf("http://") === 0) return url;
    return IMG_URL + (url.charAt(0) === "/" ? url : "/" + url);
  }

  function obtenerImagenPais(atributos) {
    var imagenPredeterminada = IMG_URL + "/uploads/sin_imagen_d36205f0e8.png";
    var country = atributos && atributos.country;
    if (!country) return imagenPredeterminada;
    var posiblesImagenes = [
      country.data && country.data.attributes && country.data.attributes.image && country.data.attributes.image.data && country.data.attributes.image.data.attributes && country.data.attributes.image.data.attributes.url,
      country.data && country.data.attributes && country.data.attributes.image && country.data.attributes.image.url,
      country.attributes && country.attributes.image && country.attributes.image.data && country.attributes.image.data.attributes && country.attributes.image.data.attributes.url,
      country.attributes && country.attributes.image && country.attributes.image.url,
      country.image && country.image.data && country.image.data.attributes && country.image.data.attributes.url,
      country.image && country.image.url,
      country.data && country.data.image && country.data.image.url
    ];
    for (var i = 0; i < posiblesImagenes.length; i++) {
      var url = posiblesImagenes[i];
      if (typeof url === "string" && url.length > 0) return completarUrlImagen(url);
    }
    return imagenPredeterminada;
  }

  function obtenerHora(atributos) {
    return (atributos && (atributos.diary_hour || atributos.hour || atributos.hora)) || "";
  }

  function obtenerDescripcion(atributos) {
    return (atributos && (atributos.diary_description || atributos.description || atributos.title || atributos.nombre)) || "Evento deportivo";
  }

  function convertirHora(hora) {
    if (!hora) return "--:--";
    try {
      var DateTime = window.luxon && luxon.DateTime;
      if (!DateTime) return hora.substring(0, 5);
      var fechaHora;
      if (hora.indexOf("T") !== -1 || hora.slice(-1) === "Z") {
        fechaHora = DateTime.fromISO(hora, { zone: "America/Lima" });
      } else {
        fechaHora = DateTime.fromFormat(hora.substring(0, 8), "HH:mm:ss", { zone: "America/Lima" });
        if (!fechaHora.isValid) {
          fechaHora = DateTime.fromFormat(hora.substring(0, 5), "HH:mm", { zone: "America/Lima" });
        }
      }
      if (!fechaHora.isValid) return hora.substring(0, 5);
      return fechaHora.toLocal().toFormat("HH:mm");
    } catch (error) {
      return hora.substring(0, 5);
    }
  }

  function formatearFecha(fecha) {
    return new Date(fecha).toLocaleDateString("es-ES", { year: "numeric", month: "long", day: "numeric" });
  }

  function escaparHtml(valor) {
    if (valor === null || valor === undefined) return "";
    return String(valor)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  function crearHtmlEmbeds(embeds) {
    if (!Array.isArray(embeds) || embeds.length === 0) {
      return `<div class="submenu" style="padding-top:8px;"><li style="padding:0.5rem 0;width:100%;display:flex;align-items:center;list-style:none;color:#718096;font-family:Arial, Helvetica, sans-serif;font-size:15px;">Señal próximamente</li></div>`;
    }
    return embeds.map(function (embed, index) {
      var ea = obtenerAtributos(embed);
      var enlace = ea.embed_iframe || ea.url || ea.link || "#";
      var nombre = ea.embed_name || ea.name || ea.nombre || "OP" + (index + 1);
      return `<div class="submenu" style="padding-top:8px;"><a href="${escaparHtml(enlace)}" class="submenu-item" style="font-size:0.875rem;color:#4a5568;text-decoration:none;"><li style="padding:0.5rem 0;width:100%;display:flex;align-items:center;list-style:none;"><img src="https://img.icons8.com/?size=10&id=59862&format=png&color=000000" alt="Ver" width="10" height="10" loading="lazy" decoding="async" style="margin-right:0.5rem;"><span style="font-family:Arial, Helvetica, sans-serif;font-size:15px;">${escaparHtml(nombre)}</span></li></a></div>`;
    }).join("");
  }

  function mostrarAgenda(resultado) {
    var menuElement = document.getElementById("menu");
    var titleAgendaElement = document.getElementById("title-agenda");
    if (!menuElement) return false;
    var eventos = Array.isArray(resultado) ? resultado : resultado && resultado.data;
    if (!Array.isArray(eventos) || eventos.length === 0) return false;

    var eventosOrdenados = eventos.slice().sort(function (a, b) {
      return obtenerHora(obtenerAtributos(a)).localeCompare(obtenerHora(obtenerAtributos(b)));
    });

    var html = "";
    eventosOrdenados.forEach(function (evento) {
      var atributos = obtenerAtributos(evento);
      var hora = obtenerHora(atributos);
      var descripcion = obtenerDescripcion(atributos);
      var imagen = obtenerImagenPais(atributos);
      var embeds = obtenerEmbeds(atributos);
      html += `<li class="toggle-submenu" style="padding:0.5rem;border-radius:0.5rem;cursor:pointer;list-style:none;display:block;"><div style="display:flex;align-items:center;justify-content:space-between;"><div style="display:flex;align-items:center;width:100%;"><time datetime="${escaparHtml(hora)}" data-hora="${escaparHtml(hora)}" style="width:3.5rem;min-width:3.5rem;text-align:center;font-weight:700;font-size:15px;font-family:Arial, Helvetica, sans-serif;">${escaparHtml(convertirHora(hora))}</time><img src="${escaparHtml(imagen)}" alt="" width="24" height="24" loading="lazy" decoding="async" style="margin-left:0.5rem;object-fit:cover;height:1.5rem;width:1.5rem;"><span style="flex:1;margin-left:1rem;text-align:left;font-weight:700;color:#2d3748;font-family:Arial, Helvetica, sans-serif;font-size:15px;">${escaparHtml(descripcion)}</span></div></div><ul style="margin-left:1rem;border-radius:0.5rem;display:none;">${crearHtmlEmbeds(embeds)}</ul></li>`;
    });

    if (!html) {
      html = `<li style="padding:1rem;text-align:center;list-style:none;font-family:Arial, Helvetica, sans-serif;">No hay eventos disponibles.</li>`;
    }

    if (html !== ultimoContenido) {
      menuElement.innerHTML = html;
      ultimoContenido = html;
    }

    if (titleAgendaElement) {
      titleAgendaElement.textContent = "Agenda - " + formatearFecha(new Date());
    }
    return true;
  }

  function obtenerFechaCache() {
    var ahora = new Date();
    var month = String(ahora.getMonth() + 1).padStart(2, "0");
    var day = String(ahora.getDate()).padStart(2, "0");
    return ahora.getFullYear() + "-" + month + "-" + day;
  }

  function obtenerClaveCache() {
    return "agenda_cache_" + obtenerFechaCache() + "_" + encodeURIComponent(AGENDA_URL);
  }

  function guardarCache(resultado) {
    try {
      localStorage.setItem(obtenerClaveCache(), JSON.stringify({ timestamp: Date.now(), data: resultado }));
    } catch (error) {}
  }

  function cargarCache() {
    try {
      var contenido = localStorage.getItem(obtenerClaveCache());
      if (!contenido) return null;
      var cache = JSON.parse(contenido);
      if (!cache || !cache.data || !cache.timestamp) return null;
      return cache;
    } catch (error) {
      return null;
    }
  }

  function programarActualizacion() {
    if (temporizadorAgenda) clearTimeout(temporizadorAgenda);
    var retraso = REFRESH_MIN_MS + Math.floor(Math.random() * REFRESH_RANDOM_MS);
    temporizadorAgenda = setTimeout(function () {
      if (document.visibilityState === "visible") {
        obtenerAgenda();
      }
      programarActualizacion();
    }, retraso);
  }

  function obtenerAgenda() {
    if (solicitudEnCurso) return solicitudEnCurso;
    solicitudEnCurso = (async function () {
      var controller = new AbortController();
      var timeout = setTimeout(function () { controller.abort(); }, REQUEST_TIMEOUT_MS);
      try {
        var response = await fetch(AGENDA_URL, {
          method: "GET",
          cache: "default",
          credentials: "omit",
          headers: { "Accept": "application/json" },
          signal: controller.signal
        });
        if (!response.ok) throw new Error("Error HTTP " + response.status);
        var resultado = await response.json();
        var eventos = Array.isArray(resultado) ? resultado : resultado && resultado.data;
        if (!Array.isArray(eventos) || eventos.length === 0) {
          throw new Error("El JSON no contiene eventos válidos");
        }
        guardarCache(resultado);
        ultimaActualizacion = Date.now();
        mostrarAgenda(resultado);
      } catch (error) {
        console.error("Error al cargar la agenda:", error);
        var cacheActual = cargarCache();
        if (cacheActual && cacheActual.data) {
          mostrarAgenda(cacheActual.data);
          return;
        }
        // Sin cache se mantiene el respaldo estatico ya visible en la pagina.
      } finally {
        clearTimeout(timeout);
        solicitudEnCurso = null;
      }
    })();
    return solicitudEnCurso;
  }

  function convertirHorasEstaticas() {
    try {
      document.querySelectorAll("[data-hora]").forEach(function (el) {
        var hora = el.getAttribute("data-hora") || "";
        if (hora) el.textContent = convertirHora(hora);
      });
    } catch (error) {}
  }

  function iniciarAgenda() {
    convertirHorasEstaticas();
    var menuElement = document.getElementById("menu");
    if (menuElement) ultimoContenido = menuElement.innerHTML;

    var cache = cargarCache();
    if (cache) {
      if (mostrarAgenda(cache.data)) {
        ultimaActualizacion = Number(cache.timestamp) || 0;
      }
    }

    var cacheEsReciente = cache && Date.now() - cache.timestamp < CACHE_FRESH_MS;
    if (!cacheEsReciente) {
      obtenerAgenda();
    }
    programarActualizacion();
  }

  document.addEventListener("DOMContentLoaded", function () {
    // Delegacion: funciona tambien con el HTML insertado en vivo.
    document.addEventListener("click", function (event) {
      if (event.target && event.target.closest && event.target.closest(".submenu-item")) return;
      var toggle = event.target && event.target.closest && event.target.closest(".toggle-submenu");
      if (!toggle) return;
      var submenu = toggle.querySelector(":scope > ul");
      if (!submenu) return;
      document.querySelectorAll(".toggle-submenu").forEach(function (el) {
        if (el === toggle) return;
        var ul = el.querySelector(":scope > ul");
        if (!ul) return;
        if (window.jQuery) { jQuery(ul).slideUp(); } else { ul.style.display = "none"; }
      });
      if (window.jQuery) { jQuery(submenu).slideToggle(); }
      else { submenu.style.display = (submenu.style.display === "none" || !submenu.style.display) ? "block" : "none"; }
    });

    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState !== "visible") return;
      if (Date.now() - ultimaActualizacion >= CACHE_FRESH_MS) obtenerAgenda();
    });

    window.addEventListener("online", function () {
      if (document.visibilityState === "visible") obtenerAgenda();
    });

    iniciarAgenda();
  });
})();
"""


def main():
    data = fetch_data()
    events = data if isinstance(data, list) else data.get("data", [])
    assert isinstance(events, list) and events, "Sin eventos"

    events_sorted = sorted(events, key=lambda e: get_hour(attrs(e)))

    html_parts = []
    total_links = 0
    no_link_events = []

    for ev in events_sorted:
        a = attrs(ev)
        hora = get_hour(a)
        desc = get_desc(a)
        img = get_country_img(a)
        embeds = get_embeds(a)

        if embeds:
            embeds_html = ""
            for idx, emb in enumerate(embeds):
                ea = attrs(emb)
                link = ea.get("embed_iframe") or ea.get("url") or ea.get("link") or "#"
                name = ea.get("embed_name") or ea.get("name") or ea.get("nombre") or ("OP" + str(idx + 1))
                total_links += 1
                embeds_html += f"""
          <div class="submenu" style="padding-top:8px;">
            <a href="{esc(link)}" class="submenu-item" style="font-size:0.875rem;color:#4a5568;text-decoration:none;">
              <li style="padding:0.5rem 0;width:100%;display:flex;align-items:center;list-style:none;">
                <img src="{esc(ICON)}" alt="Ver" width="10" height="10" loading="lazy" decoding="async" style="margin-right:0.5rem;">
                <span style="font-family:Arial, Helvetica, sans-serif;font-size:15px;">{esc(name)}</span>
              </li>
            </a>
          </div>"""
        else:
            no_link_events.append(f"{hora} {desc!r}")
            embeds_html = """
      <div class="submenu" style="padding-top:8px;">
        <li style="padding:0.5rem 0;width:100%;display:flex;align-items:center;list-style:none;color:#718096;font-family:Arial, Helvetica, sans-serif;font-size:15px;">Señal próximamente</li>
      </div>"""

        hora_visible = hora[:5] if hora else "--:--"
        html_parts.append(f"""
        <li class="toggle-submenu" style="padding:0.5rem;border-radius:0.5rem;cursor:pointer;list-style:none;display:block;">
          <div style="display:flex;align-items:center;justify-content:space-between;">
            <div style="display:flex;align-items:center;width:100%;">
              <time datetime="{esc(hora)}" data-hora="{esc(hora)}" style="width:3.5rem;min-width:3.5rem;text-align:center;font-weight:700;font-size:15px;font-family:Arial, Helvetica, sans-serif;">{esc(hora_visible)}</time>
              <img src="{esc(img)}" alt="" width="24" height="24" loading="lazy" decoding="async" style="margin-left:0.5rem;object-fit:cover;height:1.5rem;width:1.5rem;">
              <span style="flex:1;margin-left:1rem;text-align:left;font-weight:700;color:#2d3748;font-family:Arial, Helvetica, sans-serif;font-size:15px;">{esc(desc)}</span>
            </div>
          </div>
          <ul style="margin-left:1rem;border-radius:0.5rem;display:none;">{embeds_html}
          </ul>
        </li>""")

    months = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    dates = sorted({attrs(e).get("date_diary", "") for e in events_sorted if attrs(e).get("date_diary")})
    if dates:
        y, m, d = dates[-1].split("-")
        title_date = f"{int(d)} de {months[int(m) - 1]} de {y}"
    else:
        title_date = ""

    menu_html = "\n".join(html_parts) if html_parts else """
      <li style="padding:1rem;text-align:center;list-style:none;font-family:Arial, Helvetica, sans-serif;">No hay eventos disponibles.</li>"""

    doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="robots" content="noindex,nofollow,noarchive">
    <!-- Base para que los href relativos originales (/embed/...) resuelvan contra el origen. El atributo href se mantiene tal cual viene en el JSON. Quitar esta linea si se aloja en el mismo dominio. -->
    <base href="{ORIGIN}/">
    <title>Agenda</title>
    <style>
        html,
        body {{
            margin: 0;
            padding: 0;
            width: 100%;
            background: #ffffff;
            font-family: Arial, Helvetica, sans-serif;
        }}

        #wraper {{
            width: 100%;
            max-width: 900px;
            margin: 0 auto;
            padding: 10px;
            box-sizing: border-box;
        }}

        .agenda-header {{
            padding: 8px 10px;
        }}

        #title-agenda {{
            margin: 0;
            font-size: 20px;
        }}

        #menu {{
            margin: 0;
            padding: 0;
            width: 100%;
        }}
    </style>
    <script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/luxon@3/build/global/luxon.min.js"></script>
</head>
<body>
<div id="wraper">
    <div class="agenda-header">
        <h2 id="title-agenda">Agenda - {esc(title_date)}</h2>
    </div>
    <ul id="menu">{menu_html}
    </ul>
</div>
<script>{SCRIPT_JS}</script>
</body>
</html>
"""

    for name in ("index.html", "agenda.html"):
        out = ROOT / name
        out.write_text(doc, encoding="utf-8")
        print(f"{name}: {out.stat().st_size} bytes")

    print(f"events={len(events_sorted)} links={total_links} dates={dates} title_date={title_date}")
    print(f"no_link_events={len(no_link_events)}")
    for n in no_link_events:
        print("  SIN_ENLACE:", n)


if __name__ == "__main__":
    main()
