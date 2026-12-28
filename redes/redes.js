"use strict";
// Disciplinas, redes, elementos, diámetros, medidas y alertas de instalaciones. Usa las funciones de lectura de ../calculo.js.

const DISC = {
  hidro: { name: "Hidrosanitaria", color: "#1f6fd6" },
  rci:   { name: "Contra incendios", color: "#d3202f" },
  gas:   { name: "Gas", color: "#e0b400" },
  hvac:  { name: "Aire acondicionado y ventilación", color: "#12a594" },
  elec:  { name: "Eléctrica", color: "#f27a1a" },
  tel:   { name: "Voz, datos y seguridad", color: "#8e44ad" },
  otra:  { name: "Sin disciplina", color: "#7a7f87" }
};
// Redes de cada disciplina, de lo más preciso a lo general. «vague»: se reconoce la disciplina, pero no la red.
// lines: solo aplica a tuberías y sus accesorios; ducts: solo a ductos y aire.
const NET = {
  alarma:   { disc: "tel", name: "Detección y alarma", color: "#c2185b", re: /FIRE ALARM|\bALARMA|DETECTOR|DETECCION|ESTROBO|\bSTROBO?|\bSIRENA/ },
  rci:      { disc: "rci", name: "Red contra incendios", color: "#d3202f", re: /INCENDIO|\bRCI\b|\bPCI\b|FIRE ?(PROTECT|SUPPRES|SPRINK|HYDR|HOSE)|SPRINKLER|ROCIADOR|SIAMESA|HIDRANTE|TUBERIA (HUMEDA|SECA)|PREACCION|EXTINTOR|EXTINGUISH/ },
  refrig:   { disc: "hvac", name: "Refrigerante", color: "#6a5acd", re: /REFRIGERA(NTE|CION|NT)|LINEA DE (LIQUIDO|SUCCION)|LIQUID LINE|SUCTION LINE/ },
  condens:  { disc: "hvac", name: "Drenaje de condensados", color: "#5f8f8f", re: /CONDENSAD[OA]S?\b|CONDENSATE/ },
  helada:   { disc: "hvac", name: "Agua helada y de condensación", color: "#2e8bc0", re: /AGUA (HELADA|FRIA HIDRONICA|DE CONDENSACION)|CHILLED ?WATER|CONDENSER ?WATER|HYDRONIC|HIDRONIC|\bCHW[SR]?\b/ },
  retorno:  { disc: "hvac", name: "Aire de retorno", color: "#c774b2", re: /RETURN ?AIR|AIRE DE RETORNO|RETORNO DE AIRE/ },
  extraccion: { disc: "hvac", name: "Extracción", color: "#9e8b16", re: /EXHAUST|EXTRACCION|(?<!TOMA )EXTRACTOR|AIRE VICIADO/ },
  exterior: { disc: "hvac", name: "Aire exterior", color: "#4caf50", re: /OUTSIDE ?AIR|FRESH ?AIR|AIRE (EXTERIOR|FRESCO|NUEVO)/ },
  suministro: { disc: "hvac", name: "Aire de suministro", color: "#00b8d4", re: /SUPPLY ?AIR|AIRE DE (SUMINISTRO|IMPULSION)|(SUMINISTRO|IMPULSION) DE AIRE/ },
  gas:      { disc: "gas", name: "Red de gas", color: "#e0b400", re: /\bGAS\b|\bGLP\b|NATURAL ?GAS/ },
  caliente: { disc: "hidro", name: "Agua caliente", color: "#e8472b", re: /AGUA CALIENTE|HOT ?WATER|\bACS\b|\bDHW\b|RECIRCULA|CALENTADOR|WATER HEATER/ },
  lluvia:   { disc: "hidro", name: "Aguas lluvias", color: "#00897b", re: /LLUVIA|PLUVIAL|STORM|RAIN ?WATER|ROOF DRAIN/ },
  ventsan:  { disc: "hidro", name: "Ventilación sanitaria", color: "#7cb342", lines: true, re: /\bVENT\b|VENTILACION|REVENTILA|\bVENTEO/ },
  residual: { disc: "hidro", name: "Aguas residuales", color: "#8b5a2b", system: /\bSANITARI[AO]\b/, re: /RESIDUAL|AGUAS? (NEGRA|SERVIDA|GRIS)|SANITARY|WASTE ?WATER|SEWAGE|\bSEWER|ALCANTARILL/ },
  fria:     { disc: "hidro", name: "Agua fría", color: "#1f6fd6", re: /AGUA FRIA|COLD ?WATER|\bDCW\b|AGUA POTABLE|POTABLE WATER/ },
  aparatos: { disc: "hidro", name: "Aparatos sanitarios", color: "#5c6bc0", re: /SANITARIO\b(?! PVC)|INODORO|TOILET|LAVAMANOS|LAVAPLATOS|LAVADERO|\bORINAL|\bDUCHA|GRIFER|\bSINK\b|LAVATORY|URINAL|SHOWER/, points: true },
  tierra:   { disc: "elec", name: "Puesta a tierra y apantallamiento", color: "#4e7d2d", re: /PUESTA A TIERRA|GROUNDING|APANTALLA|PARARRAYO|FRANKLIN|LIGHTNING/ },
  luz:      { disc: "elec", name: "Iluminación", color: "#ffb300", re: /ILUMINACION|LUMINARIA|LAMPARA|LIGHTING|LIGHT FIXTURE|\bBALA\b|\bLED\b/ },
  fuerza:   { disc: "elec", name: "Fuerza y tomas", color: "#f4511e", re: /TOMACORRIENTE|\bTOMA (DOBLE|SENCILL|TRIFILAR|GFCI|ELECTRIC|REGULAD|NORMAL|BIFASIC|TRIFASIC|MONOFASIC)|RECEPTACLE|INTERRUPTOR|\bPOWER\b|\bFUERZA\b|ACOMETIDA/ },
  datos:    { disc: "tel", name: "Voz, datos y TV", color: "#8e44ad", re: /\bDATOS?\b|\bDATA\b|\bVOZ\b|TELEFON|TELECOM|COMUNICACI|COMMUNICATION|\bTV\b|TELEVISION|\bRJ ?45\b|FIBRA OPTICA|CABLEADO ESTRUCTURADO/ },
  seguridad: { disc: "tel", name: "Seguridad y control", color: "#5e35b1", re: /\bCCTV\b|SEGURIDAD|SECURITY|CONTROL DE ACCESO|ACCESS CONTROL|CITOFON|NURSE CALL/ },
  desague:  { disc: "hidro", name: "Desagües, red sin precisar", color: "#a9826a", vague: true, re: /DESAGUE|\bSANITARIA\b|\bPVC ?S\b|\bSUMIDERO|FLOOR DRAIN|\bDRENAJE|\bBAJANTE|\bWASTE\b/ },
  abasto:   { disc: "hidro", name: "Suministro de agua, red sin precisar", color: "#64a7ea", vague: true, re: /SUMINISTRO|ACUEDUCTO|\bABASTO|\bPVC ?P\b|\bPVC PRESION/ },
  hidro:    { disc: "hidro", name: "Hidrosanitaria, red sin precisar", color: "#7793b8", vague: true, re: /HIDROSANIT|HIDRAULIC|PLUMBING|PLOMERIA|\bAGUAS?\b|\bWATER\b/ },
  aire:     { disc: "hvac", name: "Aire, red sin precisar", color: "#12a594", vague: true, re: /AIRE ACONDICIONADO|AIR ?CONDITION|\bHVAC\b|DIFUSOR|DIFFUSER|\bFAN ?COIL|MINI ?SPLIT|MANEJADORA|CASSETTE|CONDENSADORA|EVAPORADORA|\bCHILLER|VENTILADOR|\bVENTILA|AIR TERMINAL/ },
  electrica: { disc: "elec", name: "Eléctrica, red sin precisar", color: "#f27a1a", vague: true, re: /ELECTRIC|\bCONDUIT|\bEMT\b|\bIMC\b|TABLERO|PANELBOARD|TRANSFORMADOR|BANDEJA (PORTACABLE|DE CABLE)|CABLE ?TRAY|\bBREAKER|SUBESTACION/ },
  humana:   { disc: "tel", name: "Seguridad humana, red sin precisar", color: "#7b4fb0", vague: true },
  telecom:  { disc: "tel", name: "Voz y datos, red sin precisar", color: "#a06cc0", vague: true, re: /\bRACK\b/ },
  otra:     { disc: "otra", name: "Sin red", color: "#7a7f87", vague: true }
};
// Siglas usuales en el nombre del modelo, más las del manual de estilo de Plan Ingeniería (AAC, DET, ELE, GAS, HID, HSA, RCI, SSH, TEL). EXT y las demás no dicen la red. Son una pista: mandan el sistema, el nombre y la clase del elemento.
const MODEL = [["alarma", /(^|[^A-Z])(DET|DETEC\w*|ALARMA\w*)(?=[^A-Z]|$)/], ["rci", /(^|[^A-Z])(RCI|PCI|INC\w*|SPK|FP)(?=[^A-Z]|$)/], ["humana", /(^|[^A-Z])SSH(?=[^A-Z]|$)/], ["gas", /(^|[^A-Z])(GAS\w*|GLP)(?=[^A-Z]|$)/], ["electrica", /(^|[^A-Z])(ELE\w*|ELC|ILU\w*)(?=[^A-Z]|$)/], ["telecom", /(^|[^A-Z])(TEL\w*|COM|VYD|VOZ|DAT\w*|SEG\w*|CCTV)(?=[^A-Z]|$)/],
  ["aire", /(^|[^A-Z])(AA|AAC|AACC|HVAC|MEC\w*|VEN\w*|CLI\w*|AIRE\w*)(?=[^A-Z]|$)/], ["hidro", /(^|[^A-Z])(HSA|HS|HID\w*|SAN\w*|PLU\w*|PLO\w*|AF|ACS|AN|ALL)(?=[^A-Z]|$)/]];
// Cuando el nombre del archivo dice algo más que la disciplina: «HSA_SUMINISTRO», «AF», «ALL», «ILU». Solo precisa dentro de la misma disciplina.
const MODEL_FINE = [["lluvia", /(^|[^A-Z])(ALL|LLU\w*|PLUV\w*)(?=[^A-Z]|$)/], ["caliente", /(^|[^A-Z])(ACS|CPVC)(?=[^A-Z]|$)/], ["fria", /(^|[^A-Z])(AF|AP|APOT\w*)(?=[^A-Z]|$)/], ["residual", /(^|[^A-Z])(AN|AR|RESID\w*)(?=[^A-Z]|$)/], ["desague", /(^|[^A-Z])DES(AG\w*)?(?=[^A-Z]|$)/], ["abasto", /(^|[^A-Z])SUM(IN\w*)?(?=[^A-Z]|$)/], ["luz", /(^|[^A-Z])ILU\w*/], ["seguridad", /(^|[^A-Z])(CCTV|SEG\w*)(?=[^A-Z]|$)/], ["datos", /(^|[^A-Z])(VYD|VOZ|DAT\w*)(?=[^A-Z]|$)/]];
// CPVC se toma como agua caliente mientras el sistema o el nombre no digan otra cosa (criterio de Diego Paredes, 2026-12-27).
// Dentro de lo hidrosanitario, el material y las siglas del nombre suelen decir la red: «PVC- VENT», «PVC- ALL», «CAJA A.R.».
const HINT = [["ventsan", /\bVENT\b/], ["lluvia", /\bA ?LL\d*\b/], ["residual", /\bA ?R\b|\bA ?N\b/], ["caliente", /\bCPVC\b/], ["fria", /\bPVC ?P\b|\bPVC PRESION/]];
// Clases del IFC que por sí solas dicen la red.
const CLASS_NET = [["aire", /^IFC(AIRTERMINAL|DUCT|FAN$|CHILLER|COIL|COOLINGTOWER|UNITARYEQUIPMENT|DAMPER|EVAPORAT|CONDENSER)/], ["rci", /^IFCFIRESUPPRESSION/], ["luz", /^IFC(LIGHTFIXTURE|LAMP)/], ["electrica", /^IFC(CABLE|OUTLET|SWITCHINGDEVICE|ELECTRIC|TRANSFORMER|JUNCTIONBOX|PROTECTIVEDEVICE)/], ["datos", /^IFC(COMMUNICATIONS|AUDIOVISUAL)/], ["alarma", /^IFC(ALARM|SENSOR)/], ["aparatos", /^IFCSANITARYTERMINAL/], ["desague", /^IFC(WASTETERMINAL|STACKTERMINAL|INTERCEPTOR)/]];

// line: se mide por longitud. sized: debe tener diámetro o sección.
const EK = {
  tuberia:   { name: "Tuberías", unit: "m", line: true, sized: true },
  conduit:   { name: "Tubería conduit", unit: "m", line: true, sized: true },
  ducto:     { name: "Ductos", unit: "m", line: true, sized: true, sheet: true },
  bandeja:   { name: "Bandejas y canaletas", unit: "m", line: true, sized: true },
  cable:     { name: "Cables", unit: "m", line: true },
  aislamiento: { name: "Aislamientos", unit: "m", line: true },
  accesorio: { name: "Accesorios", unit: "und", sized: true },
  valvula:   { name: "Válvulas y medidores", unit: "und", sized: true },
  salida:    { name: "Aparatos y salidas", unit: "und" },
  caja:      { name: "Cajas y registros", unit: "und" },
  equipo:    { name: "Equipos", unit: "und" },
  soporte:   { name: "Soportes", unit: "und" },
  otro:      { name: "Por clasificar", unit: "und" },
  ajeno:     { name: "No es de redes", unit: "und", out: true }
};
const ALIEN = /^IFC(WALL|SLAB|COLUMN|BEAM|DOOR|WINDOW|ROOF|STAIR|RAMP|RAILING|CURTAINWALL|PLATE|MEMBER|FURNI|SYSTEMFURNI|FOOTING|PILE|REINFORC|TENDON|CEILING|GEOGRAPHIC|CIVIL|TRANSPORT)/;
const TRAY = /BANDEJA|CABLE ?TRAY|CANALETA|ESCALERILLA|\bLADDER|WIREWAY/, CONDUIT = /CONDUIT|\bEMT\b|\bIMC\b|\bRMC\b|\bTMG\b|TUBOS? (SIN|CON) UNION|CORAZA/, DUCT = /\bDUCT|\bCONDUCTOS?\b/, CABLE = /\bCABLES?\b|ALAMBRE|\bCONDUCTOR(ES)?\b|\bWIRE/;
const PIPE = /TUBERIA|\bTUBOS?\b|\bPIPES?\b|\bTUBING/, INSUL = /AISLA|INSULAT|\bLINING/, HOLD = /SOPORTE|ABRAZADERA|\bHANGER|COLGANTE|\bCLAMP|RIOSTRA SISMICA/;
const VALVE = /VALVULA|\bVALVE|\bCHEQUE\b|\bDAMPER|COMPUERTA|MEDIDOR|CONTADOR|\bMETER\b|MANOMETRO|FLUJOMETRO|FLOTADOR|REGULADOR|\bFILTRO EN YE/;
const EQUIP = /\bBOMBA|\bPUMP|TANQUE|\bTANK|CALENTADOR|\bHEATER|CALDERA|\bBOILER|CHILLER|CONDENSADORA|EVAPORADORA|FAN ?COIL|MANEJADORA|\bUMA\b|\bSPLIT|MINISPLIT|CASSETTE|VENTILADOR|EXTRACTOR|\bFAN\b|TABLERO|PANELBOARD|SWITCHBOARD|TRANSFORMADOR|TRANSFORMER|PLANTA ELECTRICA|GENERADOR|GENERATOR|\bUPS\b|\bRACK\b|GABINETE|HIDRONEUMATIC|HIDROACUMULADOR|TRAMPA DE GRASA|SUBESTACION|\bCELDA\b|\bCHILLER/;
const BOX = /\bCAJAS?\b|JUNCTION ?BOX|PULL ?BOX|CONDULET|\bCAJILLA|\bARMARIO|MANHOLE|\bPOZO\b|INSPECCION/;
const POINT = /ROCIADOR|SPRINKLER|DIFUSOR|DIFFUSER|REJILLA|GRILLE|\bLOUVER|LUMINARIA|LAMPARA|\bLED\b|\bBALA\b|\bTOMA|RECEPTACLE|INTERRUPTOR|\bSWITCH|SANITARIO|INODORO|TOILET|LAVAMANOS|LAVAPLATOS|LAVADERO|\bORINAL|DUCHA|GRIFER|SUMIDERO|TRAGANTE|\bDRAIN|SENSOR|DETECTOR|\bCAMARA|ALTAVOZ|SPEAKER|ESTROBO|\bSIRENA|PULSADOR|\bSALIDA|\bOUTLET|\bDATA|TELEFON|FRANKLIN|HIDRANTE|SIAMESA|EXTINTOR/;
const FORMS = [["Tee-yee", /\bTEE YEE/], ["Codo", /\bCODO|\bELBOW|\bBEND\b|\bCURVA/], ["Yee", /\bYEE\b|\bYE\b|\bWYE|\bY SANITARIA|\bLATERAL/], ["Tee", /\bTEE?\b|\bT SANITARIA|\bTEES\b/], ["Cruz", /\bCRUZ|\bCRUCETA|\bCROSS/], ["Reducción", /REDUC|TRANSITION|TRANSICION|\bBUJE|BUSHING/], ["Sifón", /SIFON|\bTRAP\b/], ["Brida", /\bBRIDA|\bFLANGE/], ["Tapón", /TAPON|\bCAP\b|\bTAPA|\bPLUG|\bENDCAP/], ["Unión", /\bUNION|COUPLING|COUPLER|ACOPLE|\bCOPAS?\b|\bCOPLA|CONECTOR|CONNECTOR|MANGUITO|\bUNIVERSAL/], ["Adaptador", /\bADAPT/], ["Derivación", /\bTAP\b|TAKE ?OFF|INJERTO|DERIVACION/]];
const FORM_CODE = { BEND: "Codo", JUNCTION: "Derivación", TRANSITION: "Reducción", CONNECTOR: "Unión", OBSTRUCTION: "Tapón", TEE: "Tee", CROSS: "Cruz", REDUCER: "Reducción" };

// Los nombres de propiedades se repiten miles de veces: se normalizan una sola vez.
const nameKeys = new Map(), nameKey = s => { let k = nameKeys.get(s); if (k === undefined) nameKeys.set(s, k = key(s)); return k; };
const cleanName = s => String(s).replace(/[*?~<>=]/g, " ").replace(/\s+/g, " ").trim().slice(0, 120);
const blank = s => !String(s ?? "").trim() || /^<.*>$|POR CATEGORIA|BY CATEGORY|^DEFAULT|SIN ASIGNAR|UNASSIGNED|^(UNDEFINED|NO DEFINIDO|NINGUN[OA]?|NONE|N\/?A|NOTDEFINED|USERDEFINED)$/.test(plain(s).trim());

function kindOf(cls, text, code = "") {
  const c = plain(cls), has = re => re.test(text);
  if (/^IFCCOVERING/.test(c)) return has(INSUL) ? "aislamiento" : "ajeno";
  if (ALIEN.test(c)) return "ajeno";
  if (/^IFCPIPESEGMENT/.test(c)) return has(CONDUIT) ? "conduit" : "tuberia";
  if (/^IFCDUCTSEGMENT/.test(c)) return "ducto";
  if (/^IFCCABLECARRIERSEGMENT/.test(c)) return /CONDUIT/.test(code) || (has(CONDUIT) && !has(TRAY)) ? "conduit" : "bandeja";
  if (/^IFCCABLESEGMENT/.test(c)) return "cable";
  if (/^IFCFLOWSEGMENT/.test(c)) return has(TRAY) ? "bandeja" : has(CONDUIT) ? "conduit" : has(DUCT) ? "ducto" : has(CABLE) ? "cable" : "tuberia";
  if (/FITTING/.test(c)) return has(BOX) ? "caja" : "accesorio";
  if (has(/\bCAJILLA|\bARMARIO/)) return "caja";
  if (/^IFC(JUNCTIONBOX|DISTRIBUTIONCHAMBER)/.test(c)) return "caja";
  if (/^IFC(VALVE|DAMPER|FLOWMETER)/.test(c)) return "valvula";
  if (/^IFCFIRESUPPRESSION/.test(c) && has(VALVE)) return "valvula";
  if (/^IFC(SANITARYTERMINAL|FLOWINSTRUMENT|ELECTRICAPPLIANCE)/.test(c) && has(EQUIP) && !has(NET.aparatos.re)) return "equipo";
  if (/^IFC(AIRTERMINAL(?!BOX)|SANITARYTERMINAL|WASTETERMINAL|STACKTERMINAL|FIRESUPPRESSION|LIGHTFIXTURE|LAMP|OUTLET|SWITCHINGDEVICE|AUDIOVISUAL|COMMUNICATIONS|SENSOR|ALARM|ACTUATOR|CONTROLLER|ELECTRICAPPLIANCE|FLOWINSTRUMENT)/.test(c)) return has(BOX) && !has(/LUMINARIA/) ? "caja" : "salida";
  if (/^IFC(DISCRETEACCESSORY|FASTENER|MECHANICALFASTENER)/.test(c)) return "soporte";
  // Clases generales: decide el nombre.
  if (has(HOLD)) return "soporte";
  if (has(NET.aparatos.re) && !has(PIPE) && !has(VALVE)) return "salida";
  if (has(/^TOMACORRIENTE|^TOMA /)) return "salida";
  if (has(VALVE)) return "valvula";
  if (has(EQUIP)) return "equipo";
  if (has(BOX)) return "caja";
  if (has(POINT)) return "salida";
  if (/^IFC(FLOWTERMINAL|DISTRIBUTIONCONTROL)/.test(c)) return "salida";
  if (/^IFCFLOWCONTROLLER/.test(c)) return "valvula";
  if (/^IFC(PUMP|FAN|BOILER|CHILLER|UNITARY|COIL|COMPRESSOR|CONDENSER|COOLING|EVAPORAT|HEATEXCHANGER|TANK|FLOWSTORAGE|FLOWMOVING|ENERGYCONVERSION|TRANSFORMER|ELECTRIC|FILTER|FLOWTREATMENT|INTERCEPTOR|SPACEHEATER|AIRTERMINALBOX|AIRTOAIR|HUMIDIFIER|ENGINE|BURNER|SOLAR|MEDICAL|DUCTSILENCER|MOTOR|PROTECTIVEDEVICE|TUBEBUNDLE)/.test(c)) return "equipo";
  if (FORMS.some(([, re]) => has(re))) return "accesorio";
  if (has(INSUL)) return "aislamiento";
  if (has(TRAY)) return "bandeja";
  if (has(CONDUIT)) return "conduit";
  if (has(PIPE)) return "tuberia";
  if (has(DUCT)) return "ducto";
  return "otro";
}

// La primera fuente que reconoce algo fija la disciplina; las siguientes solo precisan la red dentro de ella.
function netOf(kind, { system, text, cls, model, material = "" }) {
  const airy = kind === "ducto", tubes = /^(tuberia|accesorio|valvula|aislamiento)$/.test(kind), ok = n => !(n.lines && !tubes) && !(n.points && (tubes || airy));
  const read = s => s && Object.keys(NET).find(k => NET[k].re && ok(NET[k]) && NET[k].re.test(s));
  const service = system && (read(system) || Object.keys(NET).find(k => NET[k].system?.test(system)));
  const hard = CLASS_NET.find(([n, re]) => re.test(cls) && !(n === "aparatos" && kind === "equipo"))?.[0] || (/^(conduit|bandeja|cable)$/.test(kind) ? "electrica" : undefined);
  const byModel = MODEL.find(([, re]) => re.test(model))?.[0], words_ = words(model), code = byModel && MODEL_FINE.find(([n, re]) => NET[n].disc === NET[byModel].disc && re.test(model))?.[0];
  const found = [[service && NET[service].vague && NET.residual.system.test(system) ? "residual" : service, "Sistema"], [hard, "Clase del elemento"], [read(text), "Nombre"], [code || byModel && (byModel === "hidro" && read(words_) || byModel), "Nombre del modelo"], [read(words_), "Nombre del modelo"], [read(material), "Material"], [airy && "aire", "Nombre"]].filter(f => f[0]);
  // El conduit y las bandejas también llevan voz y datos: ahí el modelo puede decir otra cosa.
  if (/^(conduit|bandeja|cable|caja|accesorio)$/.test(kind) && byModel && NET[byModel].disc === "tel" && !service) found.unshift([byModel, "Nombre del modelo"]);
  const plastic = /\bC?PVC\b/.test(`${text} ${material}`);
  if (found.length ? NET[found[0][0]].disc === "hidro" : plastic) {
    const drains = found.some(f => /^(desague|residual|lluvia|ventsan)$/.test(f[0])), hint = HINT.find(([k, re]) => ok(NET[k]) && (re.test(text) || re.test(material)) && !(k === "fria" && drains)), hints = hint ? [[hint[0], hint[1].test(text) ? "Nombre" : "Material"]] : /\bPVC ?S\b/.test(material) ? [["residual", "Material"]] : [], at = found.findIndex(f => f[1] === "Nombre del modelo");
    found.splice(at < 0 ? found.length : at, 0, ...hints);
  }
  if (!found.length) return { net: "otra", netSource: "" };
  // Una pista general del nombre no le gana a la disciplina del modelo.
  const start = found[0][1] === "Nombre" && NET[found[0][0]].vague && byModel && NET[byModel].disc !== NET[found[0][0]].disc ? found.find(f => f[1] === "Nombre del modelo") : found[0];
  const [first, source] = start, disc = NET[first].disc, finer = found.find(f => NET[f[0]].disc === disc && !NET[f[0]].vague);
  const half = found.find(f => NET[f[0]].disc === disc && !/^(hidro|aire|electrica|telecom|humana)$/.test(f[0]));
  const best = NET[first].vague ? finer || (half || start) : start;
  return { net: best[0], netSource: best[1] || source };
}

function formOf(text, code, angle) {
  const form = FORMS.find(([, re]) => re.test(text))?.[0] || FORM_CODE[code] || "Otro accesorio";
  if (form !== "Codo") return form;
  let a = Number(angle) || 0; if (a > 0 && a <= 3.2) a *= 180 / Math.PI;
  a ||= Number(text.match(/\b(90|60|45|30|22|11)\b/)?.[1]) || 0;
  const near = [11.25, 22.5, 30, 45, 60, 90].find(v => Math.abs(v - a) <= 3);
  return near ? `Codo ${String(near).replace(".", ",")}°` : "Codo";
}

// ---- Diámetros y secciones ----
const INCH = 25.4, TRADE = [0.25, 0.375, 0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 24, 30, 36];
const FRACTION = { 0.125: "1/8", 0.25: "1/4", 0.375: "3/8", 0.5: "1/2", 0.625: "5/8", 0.75: "3/4", 0.875: "7/8" };
const inches = v => { const w = Math.floor(v + 1e-6), f = FRACTION[Math.round((v - w) * 8) / 8]; return `${w || !f ? w : ""}${w && f ? " " : ""}${f || ""}"`; };
const DN = { 8: 0.25, 10: 0.375, 15: 0.5, 20: 0.75, 25: 1, 32: 1.25, 40: 1.5, 50: 2, 65: 2.5, 80: 3, 100: 4, 125: 5, 150: 6, 200: 8, 250: 10, 300: 12 };
const mm = v => String(Math.round(v * 10) / 10).replace(".", ",");
// «2"», «50 mm (2")», «110 mm». No se convierte de milímetros a pulgadas si no es exacto: podría ser otra tubería.
function diameterName(d) {
  const inch = TRADE.find(v => Math.abs(v * INCH - d) < 0.16) ?? (Math.abs(d / INCH * 8 - Math.round(d / INCH * 8)) < 0.02 && d > 6 && Math.abs(d - Math.round(d)) > 0.02 ? Math.round(d / INCH * 8) / 8 : undefined);
  if (inch) return inches(inch);
  return DN[Math.round(d)] && Math.abs(d - Math.round(d)) < 0.05 ? `${mm(d)} mm (${inches(DN[Math.round(d)])})` : `${mm(d)} mm`;
}
function sectionName(w, h) {
  const [a, b] = [Math.max(w, h), Math.min(w, h)], whole = [a, b].every(v => Math.abs(v / INCH - Math.round(v / INCH)) < 0.02);
  return whole && ![a, b].every(v => Math.abs(v / 50 - Math.round(v / 50)) < 1e-6) ? `${Math.round(a / INCH)}" x ${Math.round(b / INCH)}"` : `${mm(a)} x ${mm(b)} mm`;
}
// outer: medida exterior en mm, como se vende el polietileno; no es el DN de una tubería en pulgadas.
const partName = s => s.outer ? `${mm(s.d)} mm` : s.d ? diameterName(s.d) : sectionName(s.w, s.h);

const NUM = "(\\d+\\/\\d+|\\d+(?:\\.\\d+)?(?:[\\s-]+\\d+\\/\\d+)?)", UNIT = "(\"|(?:MM|CM|M)(?![A-WYZ]))";
const amountOf = s => s.trim().split(/[\s-]+/).reduce((t, p) => { const [a, b] = p.split("/").map(Number); return t + (b ? a / b : a); }, 0);
const sizeText = s => plain(String(s ?? "").replace(/½/g, " 1/2").replace(/¼/g, " 1/4").replace(/¾/g, " 3/4")).replace(/''|[”“″]|\b(INCH(ES)?|PULGADAS?|PULG\b\.?|IN)\b/g, '"').replace(/(\d),(?=\d)/g, "$1.").replace(/[Ø⌀∅]/g, " ").replace(/\bDN\s*(\d+)/g, "$1 MM");
const toMm = (v, unit) => unit === '"' ? v * INCH : unit === "CM" ? v * 10 : unit === "M" ? v * 1000 : v;
// «50 mmø-50 mmø», «4"x2"», «400 mmx300 mm-200 mmx200 mm» → medidas en mm. Sin ninguna unidad devuelve [].
function parseSizes(text) {
  const s = sizeText(text), tokens = [...s.matchAll(new RegExp(`${NUM}\\s*${UNIT}?`, "g"))].map(m => ({ v: amountOf(m[1]), unit: m[2], at: m.index, end: m.index + m[0].length }));
  const last = tokens.findLast(t => t.unit)?.unit;
  if (!last) return [];
  for (let i = tokens.length - 1, u = last; i >= 0; i--) { u = tokens[i].unit || u; tokens[i].mm = toMm(tokens[i].v, u); }
  const out = [];
  for (let i = 0; i < tokens.length; i++) {
    const next = tokens[i + 1], joined = next && /^\s*X\s*$/.test(s.slice(tokens[i].end, next.at));
    if (joined) { out.push({ w: tokens[i].mm, h: next.mm }); i++; } else if (tokens[i].mm >= 4) out.push({ d: tokens[i].mm });
  }
  return out;
}
// Del nombre solo se toma lo que lleva unidad de tubería: «PVC 4"», «Ø 1/2», «D=50 mm», «110mm».
function namedSizes(name) {
  const s = sizeText(String(name).replace(/[Ø⌀∅]\s*(\d+\/\d+|\d+ \d+\/\d+|\d(?!\d))\s*(?!["\d]|mm)/gi, '$1" ')), out = [];
  for (const m of s.matchAll(new RegExp(`(?<![\\d./])${NUM}\\s*("|MM\\b)`, "g"))) { const d = toMm(amountOf(m[1]), m[2]); if (d >= 6 && d <= 1500) out.push({ d }); }
  return out;
}
// «DN15 (G1/2")» es una sola medida.
const unique = list => [...new Map(list.map(s => [partName(s), s])).values()].filter((s, i, all) => !(s.d && all.some((t, j) => j !== i && t.d && Math.abs(t.d - Math.round(t.d)) > 0.02 && Math.abs(s.d - Math.round(s.d)) < 0.02 && Math.abs((DN[Math.round(s.d)] || 0) * INCH - t.d) < 0.2)));

const NAMED = {
  size: ["TAMANO", "SIZE", "TAMANOGLOBAL", "OVERALLSIZE", "TAMANOTOTAL"],
  diameter: ["NOMINALDIAMETER", "DIAMETRONOMINAL", "DIAMETER", "DIAMETRO", "DIAMETROTAMANOCOMERCIAL", "DIAMETERTRADESIZE", "NOMINALDIAMETER1", "TAMANOCOMERCIAL", "TRADESIZE", "DN"],
  outer: ["OUTSIDEDIAMETER", "OUTERDIAMETER", "DIAMETROEXTERIOR"], radius: ["NOMINALRADIUS", "RADIONOMINAL"],
  wide: ["WIDTH", "ANCHO", "ANCHURA"], tall: ["HEIGHT", "ALTO", "ALTURA"],
  length: ["LENGTH", "LONGITUD", "LARGO", "LONGITUDDECORTE", "CUTLENGTH"], angle: ["ANGLE", "ANGULO"],
  system: ["SYSTEMTYPE", "TIPODESISTEMA", "SERVICETYPE", "TIPODESERVICIO"], systemClass: ["SYSTEMCLASSIFICATION", "CLASIFICACIONDESISTEMA", "CLASIFICACIONDELSISTEMA"], systemName: ["SYSTEMNAME", "NOMBREDESISTEMA", "NOMBREDELSISTEMA", "SYSTEMABBREVIATION", "ABREVIATURADESISTEMA"],
  category: ["CATEGORY", "CATEGORIA"], material: ["MATERIAL", "PIPESEGMENT", "SEGMENTODETUBERIA", "SEGMENTDESCRIPTION", "DESCRIPCIONDESEGMENTO"]
};
function given(raw, what) {
  for (const wanted of NAMED[what]) for (const set of raw.properties || []) if (!CALCULATED.test(nameKey(set.name))) for (const p of set.properties || []) if (nameKey(p.name) === wanted && !blank(p.value)) return p;
  return undefined;
}
const textOf = (raw, what) => { const p = given(raw, what); return p ? String(p.value).trim() : ""; };
// Una medida de tubería en mm. Trimble entrega las longitudes en mm (tipo 0); un número suelto se interpreta con ayuda de la forma.
function sizeOf(p, shape) {
  if (!p) return undefined;
  const n = toNumber(p.value);
  if (p.type === 0) return n > 0 ? n : undefined;
  const read = parseSizes(p.value)[0]?.d;
  if (read) return read;
  if (!(n > 0) || !/^[\d.,\s]+$/.test(String(p.value).trim())) return undefined;
  if (shape) return [n, n * INCH, n * 1000].reduce((a, b) => Math.abs(b - shape) < Math.abs(a - shape) ? b : a);
  return n >= 14 ? n : TRADE.includes(n) ? n * INCH : n < 1 ? n * 1000 : n * INCH;
}

// Diámetro exterior de fábrica → nominal, en pulgadas. IPS: PVC presión y conduit, acero. SAN: PVC sanitaria (3" es más delgada). CTS: cobre y CPVC.
// IPS y SAN según los manuales de Pavco Colombia; PE-AL-PE según la ficha 1216, 1620, 2025, 2632.
const OD = { san: { 1.5: 48.3, 2: 60.3, 3: 82.55, 4: 114.3, 6: 168.3, 8: 219.1, 10: 273 }, pap: { 0.5: 16, 0.625: 18, 0.75: 20, 1: 25, 1.25: 32 }, ips: { 0.5: 21.3, 0.75: 26.7, 1: 33.4, 1.25: 42.2, 1.5: 48.3, 2: 60.3, 2.5: 73, 3: 88.9, 4: 114.3, 6: 168.3, 8: 219.1, 10: 273, 12: 323.9 }, cts: { 0.5: 15.9, 0.75: 22.2, 1: 28.6, 1.25: 34.9, 1.5: 41.3, 2: 54 }, emt: { 0.5: 17.9, 0.75: 23.4, 1: 29.5, 1.25: 38.4, 1.5: 44.2, 2: 55.8, 2.5: 73, 3: 88.9, 4: 114.3 } };
function nominalFrom(od, kind, text) {
  const main = /PE ?AL ?PE/.test(text) ? "pap" : kind === "conduit" ? /\bEMT\b/.test(text) ? "emt" : "ips" : /\bCPVC\b|COBRE|COPPER/.test(text) ? "cts" : /\bPVC ?S\b|SANITARI|\bVENT|\bALL\b|LLUVIA/.test(text) ? "san" : "ips";
  const match = (table, slack) => { const best = Object.entries(OD[table]).reduce((a, b) => Math.abs(b[1] - od) < Math.abs(a[1] - od) ? b : a); return Math.abs(best[1] - od) <= slack * od ? Number(best[0]) * INCH : undefined; };
  return match(main, 0.04) ?? (main === "ips" && kind !== "conduit" ? match("san", 0.01) : kind === "conduit" ? match(main === "emt" ? "ips" : "emt", 0.01) : undefined);
}

function sizesOf(raw, kind, shape, text) {
  const od = shape?.od && shape.od * 1000, flat = shape?.w && [{ w: shape.w * 1000, h: shape.h * 1000 }], said = parseSizes(textOf(raw, "size"));
  const pipe = /^(tuberia|conduit)$/.test(kind), d = sizeOf(given(raw, "diameter"), od) ?? (given(raw, "radius") && 2 * sizeOf(given(raw, "radius"), od && od / 2));
  const w = sizeOf(given(raw, "wide")), h = sizeOf(given(raw, "tall")), full = typeName(raw.product), exact = shape?.a && !shape.seen;
  // «Familia_DN15-DN80:1/2"»: la medida es la del tipo, no el rango de la familia.
  const short = namedSizes(full.split(":").slice(1).join(":")), name = /MANOMETR|PRESSURE GAUGE/.test(plain(full)) ? [] : short.length ? short : namedSizes(full.replace(/\bDN ?\d+ ?- ?(DN)? ?\d+/gi, " "));
  if (!EK[kind].sized && !EK[kind].line && kind !== "salida") return [[], ""];
  if (kind === "accesorio") { const bores = ["NOMINALDIAMETER1", "NOMINALDIAMETER2", "NOMINALDIAMETER3"].flatMap(n => (raw.properties || []).flatMap(q => q.properties || []).filter(p => nameKey(p.name) === n).slice(0, 1)).map(p => sizeOf(p)).filter(Boolean); if (bores.length && !said.length) return [unique(bores.map(d => ({ d }))).sort((p, q) => q.d - p.d), "Propiedad del modelo"]; }
  // El tamaño escrito dice las dos bocas de una reducción; en un tramo manda el diámetro.
  if (pipe && d) return [[{ d }], "Propiedad del modelo"];
  if (said.length) return [unique(said), "Propiedad del modelo"];
  if (d) return [[{ d }], "Propiedad del modelo"];
  if (EK[kind].line && w && h) return [[{ w, h }], "Propiedad del modelo"];
  if (name.length && !/^(ducto|bandeja)$/.test(kind)) return [unique(EK[kind].line ? name.slice(0, 1) : name), "Nombre"];
  if (!EK[kind].line) return [[], ""];
  const outer = pipe && (sizeOf(given(raw, "outer"), od) || od);
  if (outer) { const n = nominalFrom(outer, kind, text); return [[{ d: n || Math.round(outer) }], n ? exact ? "Diámetro exterior exacto y tabla de fábrica" : "Estimado por el diámetro exterior" : "Diámetro exterior de la forma"]; }
  if (kind === "ducto" && od) return [[{ d: Math.abs(od - 10 * Math.round(od / 10)) <= 0.01 * od ? 10 * Math.round(od / 10) : Math.round(od) }], "Forma 3D"];
  return flat ? [[{ w: Math.round(flat[0].w), h: Math.round(flat[0].h) }], "Forma 3D"] : [[], ""];
}

// Unidad en que se vende cada materialidad. El polietileno de agua y el polipropileno van en mm; lo demás, en pulgadas.
const METRIC = new Set(["Polietileno", "Polipropileno"]), unitOf = (family, units = {}) => units[family] || (METRIC.has(family) ? "mm" : "in");
// Pasa a pulgadas una medida en mm que el catálogo vende en pulgadas: exterior exacto (60 → 2"), nominal (50 → 2") o exterior cercano (110 → 4").
function inInches(d, table) {
  if (TRADE.some(v => Math.abs(v * INCH - d) < 0.16)) return d;
  const near = slack => { const best = Object.entries(OD[table]).reduce((a, b) => Math.abs(b[1] - d) < Math.abs(a[1] - d) ? b : a); return Math.abs(best[1] - d) <= slack * d ? Number(best[0]) * INCH : undefined; };
  return near(0.02) ?? (DN[Math.round(d)] && Math.abs(d - Math.round(d)) < 0.05 ? DN[Math.round(d)] * INCH : undefined) ?? near(0.06) ?? d;
}

const MATERIALS = [["CPVC", /\bCPVC\b/], ["PVC", /\bU?PVC\b/], ["PE-AL-PE", /\bPE ?AL ?PE\b|PEALPE/], ["Polietileno", /\bHDPE\b|\bPEAD\b|POLIETILENO|POLYETHYLENE/], ["Polipropileno", /\bPPR\b|POLIPROPILENO/], ["Cobre", /\bCOBRE|COPPER/], ["Acero inoxidable", /INOXIDABLE|STAINLESS/], ["Acero galvanizado", /GALVANI/], ["Acero", /\bACERO|\bSTEEL|CARBON/], ["EMT", /\bEMT\b/], ["IMC", /\bIMC\b/], ["Hierro fundido", /HIERRO|CAST IRON/], ["Aluminio", /ALUMINI?O|ALUMINUM/]];

// Materialidad: con qué está hecho y para qué se vende. Es lo que separa las compras de una red.
const FAMILIES = [["CPVC", /\bCPVC\b/], ["PE-AL-PE", /\bPE ?AL ?PE\b/], ["PVC ventilación y lluvias", /\bPVC\b.*\b(VENT|A ?LL|LLUVIAS?)\b/], ["PVC sanitaria", /\bPVC ?S\b|\bPVC\b.*(SANITARI|DESAGUE)/], ["PVC presión", /\bPVC ?P\b|\bPVCP\b|\bPVC\b.*(PRESION|\bRDE\b|PRESSURE)/], ["EMT", /\bEMT\b/], ["IMC", /\bIMC\b/], ["Acero inoxidable", /INOXIDABLE|STAINLESS/], ["Acero galvanizado", /GALVANI|\bH ?G\b/], ["Cobre", /COBRE|COPPER/], ["Polietileno", /\bHDPE\b|\bPEAD\b|\bPE ?(80|100)\b|POLIETILENO|POLYETHYLENE/], ["Polipropileno", /\bPPR\b|POLIPROPILENO/], ["Acero", /\bACERO|\bSTEEL|CARBON|RANURAD[OA]|GRUVLOK/], ["Hierro fundido", /HIERRO|DUCTILE IRON|CAST IRON/], ["Bronce y latón", /BRONCE|BRONZE|BRASS|LATON/], ["PVC", /\bPVC\b/], ["Aluminio", /ALUMINI?O|ALUMINUM/]];
function familyOf(typeText, material, disc, kind) {
  const read = t => { const f = FAMILIES.find(([, re]) => re.test(t))?.[0]; return f === "PVC" && /^(elec|tel)$/.test(disc) ? "Conduit PVC" : f; }, name = read(typeText), made = read(words(material));
  // El nombre del tipo manda sobre el material: a veces toda una red comparte un solo material de Revit.
  const vented = made === "PVC ventilación y lluvias" && /^PVC( sanitaria)?$/.test(name || ""), family = vented || (name === "PVC" && /^PVC/.test(made || "")) ? made : name || made;
  if (!family) return { family: kind === "salida" || kind === "equipo" ? "No aplica" : NO_MATERIAL, familySource: "" };
  const broad = f => ({ "Acero galvanizado": "Acero", EMT: "Acero", IMC: "Acero", "Hierro fundido": "Acero", "PVC ventilación y lluvias": "PVC sanitaria", "Conduit PVC": "PVC" })[f] || f;
  return { family, familySource: family === name ? "Nombre del tipo" : "Material del modelo", madeOf: name && made && made !== "PVC" && name !== "PVC" && broad(name) !== broad(made) ? made : undefined };
}

// Forma de un tramo recto: eje, longitud y sección. t: triángulos en metros.
function segmentShape(t) {
  const n = t.length / 9, normals = [], areas = []; let total = 0, volume = 0;
  for (let i = 0; i < n; i++) {
    const o = i * 9, a = [0, 1, 2].map(k => t[o + 3 + k] - t[o + k]), b = [0, 1, 2].map(k => t[o + 6 + k] - t[o + k]), c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], l = Math.hypot(...c);
    if (!l) continue;
    normals.push(c.map(v => v / l)); areas.push(l / 2); total += l / 2;
    for (let k = 0; k < 3; k++) volume += (t[o + k] - t[k]) * c[k] / 6;
  }
  if (!total) return undefined;
  const dot = (p, q) => p[0] * q[0] + p[1] * q[1] + p[2] * q[2], cross = (p, q) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];
  const axes = [], order = areas.map((_, i) => i).sort((a, b) => areas[b] - areas[a]);
  for (const i of order) { if (axes.length > 60) break; if (!axes.some(a => Math.abs(dot(a, normals[i])) > 0.9995)) axes.push(normals[i]); }
  const other = axes.find(a => Math.abs(dot(a, axes[0])) < 0.95);
  if (other) { const c = cross(axes[0], other), l = Math.hypot(...c); axes.push(c.map(v => v / l)); }
  const extent = (a, visit) => { let lo = Infinity, hi = -Infinity; for (let i = 0; i < t.length; i += 3) { const v = t[i] * a[0] + t[i + 1] * a[1] + t[i + 2] * a[2]; if (v < lo) lo = v; if (v > hi) hi = v; } return [lo, hi]; };
  // Extrusión: todas las caras son paralelas o perpendiculares al eje.
  const fits = axes.map(a => { let bad = 0; normals.forEach((q, i) => { const c = Math.abs(dot(a, q)); if (c > 0.03 && c < 0.999) bad += areas[i]; }); const [lo, hi] = extent(a); return { a, bad: bad / total, long: hi - lo }; }).filter(f => f.bad < 0.2);
  const clean = fits.filter(f => f.bad < 0.02), list = clean.length ? clean : fits.sort((a, b) => a.bad - b.bad).slice(0, 1);
  if (!list.length) return Math.abs(volume) > 0 ? { length: total * total / (4 * Math.PI * Math.abs(volume)), od: 4 * Math.abs(volume) / total, curved: true, options: [] } : undefined;
  const best = list.reduce((a, b) => b.long > a.long ? b : a), a = best.a;
  let side = normals[order.find(i => Math.abs(dot(a, normals[i])) < 0.03)];
  if (!side) return { length: best.long, options: [], up: Math.abs(a[2]) };
  const v = cross(a, side), [u0, u1] = extent(side), [v0, v1] = extent(v);
  let flat = 0, around = 0; normals.forEach((q, i) => { if (Math.abs(dot(a, q)) < 0.03) { around += areas[i]; const c = Math.abs(dot(side, q)); if (c < 0.02 || c > 0.999) flat += areas[i]; } });
  const [w0, w1] = extent(a), at = w => a.map((q, k) => q * w + side[k] * (u0 + u1) / 2 + v[k] * (v0 + v1) / 2), out = { length: best.long, options: list.map(f => f.long), up: Math.abs(a[2]), a: at(w0), b: at(w1), seen: true };
  if (flat > 0.98 * around) return { ...out, w: u1 - u0, h: v1 - v0 };
  let r = 0; for (let i = 0; i < t.length; i += 3) r = Math.max(r, Math.hypot(t[i] * side[0] + t[i + 1] * side[1] + t[i + 2] * side[2] - (u0 + u1) / 2, t[i] * v[0] + t[i + 1] * v[1] + t[i + 2] * v[2] - (v0 + v1) / 2));
  return { ...out, od: 2 * r };
}

// Trimble escribe los materiales por capas como «Layer1.Material».
const layersOf = raw => (raw.properties || []).filter(s => /^IFCMATERIAL/.test(nameKey(s.name))).flatMap(s => s.properties || []).filter(p => /^LAYER\d+MATERIAL$/.test(nameKey(p.name))).map(p => String(p.value ?? "")).filter((n, i, all) => !blank(n) && all.indexOf(n) === i).slice(0, 3);
const NO_SIZE = "Sin diámetro", ANY_SIZE = "No aplica", NO_SYSTEM = "Sin sistema";
// raw: lo que entrega el visor. ifc: { shape, box, cls, code, typeName, systems, names } leído del archivo, si se pudo.
function measureNet(raw, ifc = {}, edits = { kinds: {}, nets: {} }) {
  // Trimble muestra la clase del tipo como un grupo de propiedades: «IfcPipeFittingType».
  const typed = (raw.properties || []).find(s => /^IFC\w+TYPE$/.test(nameKey(s.name))), typedAs = typed && nameKey(typed.name).slice(0, -4);
  if (!ifc.cls && typedAs && !/^IFC(BUILDINGELEMENTPROXY|DISTRIBUTIONELEMENT|MEMBER|PLATE|FURNITURE)/.test(typedAs)) ifc = { ...ifc, cls: typedAs };
  const own = plain(raw.cls) || "SIN CLASE", cls = /^IFC(FLOW|DISTRIBUTION|ENERGYCONVERSION|BUILDINGELEMENTPROXY|ELECTRICDISTRIBUTION)/.test(own) && ifc.cls ? ifc.cls : own;
  const type = typeName(raw.product), typeKey = `${own}|${type}`, category = textOf(raw, "category"), text = words(`${raw.product?.name || ""} ${raw.product?.objectType || ""} ${ifc.typeName || ""} ${category}`);
  let kind = kindOf(cls, text, ifc.code);
  const system = [textOf(raw, "system"), textOf(raw, "systemClass"), ...[...(ifc.systems || []), ...(raw.systems || [])].flatMap(s => [s.type, s.name]), textOf(raw, "systemName")].filter(s => !blank(s)), model = plain(raw.model).replace(/\.\w+$/, "");
  const material = words([...(ifc.names || []), textOf(raw, "material"), ...layersOf(raw)].join(" ")), seen3 = geometryOf(raw);
  if (kind === "bandeja" && seen3.shape?.od && !TRAY.test(text)) kind = "conduit";
  let net = netOf(kind, { system: words(system.join(" ")), text, cls, model, material });
  // En redes eléctricas y de datos, un tubo o un «ducto» es canalización.
  if (/^(tuberia|ducto)$/.test(kind) && /^(elec|tel)$/.test(NET[net.net].disc) && !/^IFCDUCT/.test(cls)) kind = "conduit";
  if (EK[edits.kinds[typeKey]]) { kind = edits.kinds[typeKey]; net = netOf(kind, { system: words(system.join(" ")), text, cls, model, material }); }
  const systemName_ = system.length ? cleanName(system[0]).replace(/[\s_-]+\d+$/, "") : NO_SYSTEM, netKey = `${model}|${systemName_}|${net.net}`;
  const k = EK[kind], e = { ...raw, properties: undefined, cls, type, typeKey, kind, ...net, netKey, system: systemName_, disc: NET[net.net].disc, name: raw.product?.name || type };
  if (k.out) return { ...e, sizeName: ANY_SIZE, form: "", material: NO_MATERIAL, family: "No aplica" };

  const found = [...(ifc.names || []), textOf(raw, "material"), ...layersOf(raw)].filter(n => !blank(n)).map(cleanName), guess = MATERIALS.find(([, re]) => re.test(words(`${text} ${words(system.join(" "))}`)));
  e.material = [...new Set(found)].join(" + ") || (guess && !/^(equipo|salida)$/.test(kind) ? guess[0] : NO_MATERIAL); e.materialSource = found.length ? "Modelo" : e.material !== NO_MATERIAL ? "Nombre" : "";
  Object.assign(e, familyOf(words(`${raw.product?.name || ""} ${raw.product?.objectType || ""} ${ifc.typeName || ""}`), e.materialSource === "Modelo" ? e.material : "", e.disc, kind));
  const b = raw.box, box = ifc.box || b && { min: ["x", "y", "z"].map(q => b.min[q]), max: ["x", "y", "z"].map(q => b.max[q]) }, dims = box && box.max.map((v, i) => v - box.min[i]);
  e.box3 = seen3.body || box;
  // En coordenadas reales el visor redondea sus cajas a varios centímetros: entonces no sirven para el diámetro.
  const rough = !ifc.box && box && Math.max(...box.min.map(Math.abs)) > FAR;
  e.body = seen3.body || (box && !rough ? bodyOfBox(box) : undefined);
  let shape = k.line ? seen3.shape || ifc.shape : undefined;
  // Sin la forma, la caja sirve si el tramo va paralelo a los ejes: dos lados iguales y uno largo.
  if (!shape && k.line && dims && !rough) { const [x, y, z] = [...dims].sort((p, q) => p - q); if (x > 0 && y <= 1.12 * x && z > y) shape = { length: z, od: y, options: [z], boxed: true, up: dims[2] === z ? 1 : 0 }; }
  if (shape?.a) Object.assign(e, { a: shape.a, b: shape.b, od: shape.od });
  const [read, readFrom] = sizesOf(raw, kind, shape, `${text} ${words(e.material)}`);
  let sizes = read, source = readFrom;
  // Una sola unidad por materialidad: así no aparecen 50 mm y 2" como si fueran dos tuberías.
  const unit = unitOf(e.family, edits.units), pipeOd = shape?.od && shape.od * 1000;
  if (!/^(ducto|bandeja)$/.test(kind) && (e.family !== NO_MATERIAL && e.family !== "No aplica" || kind === "valvula")) {
    const metric = d => Number(Object.keys(DN).find(n => Math.abs(DN[n] * INCH - d) < 0.2)) || d;
    if (unit === "mm" && !METRIC.has(e.family)) sizes = sizes.map(s => s.d ? { d: metric(inInches(s.d, "ips")) } : s);
    else if (unit === "mm" && kind === "tuberia" && pipeOd && !shape.boxed) { sizes = [{ d: Math.round(pipeOd), outer: true }]; source = "Diámetro exterior, que es el nominal en mm"; }
    else if (unit === "in" && e.net === "refrig" && pipeOd) { sizes = [{ d: Math.round(pipeOd / INCH * 8) / 8 * INCH }]; source = "Diámetro exterior exacto"; }
    else if (unit === "in" && !/^Diámetro exterior de la forma/.test(source)) {
      const to = unique(sizes.map(s => s.d ? { d: inInches(s.d, /^PVC (sanit|vent)/.test(e.family) ? "san" : e.family === "PE-AL-PE" ? "pap" : e.family === "EMT" ? "emt" : /^(CPVC|Cobre)$/.test(e.family) ? "cts" : "ips") } : s));
      if (to.some((s, i) => s.d !== sizes[i]?.d)) { sizes = to; source = `${source}, pasado de mm a pulgadas`; }
    }
  }
  e.sizes = sizes; e.sizeSource = source; e.guessed = /^(Estimado|Diámetro exterior de la forma)/.test(source);
  e.size = sizes.length ? Math.max(...sizes.map(s => s.d || Math.max(s.w, s.h))) : undefined;
  e.sizeName = sizes.length ? sizes.slice(0, 4).sort((p, q) => (q.d || q.w) - (p.d || p.w)).map(partName).join(" x ") : k.sized ? NO_SIZE : ANY_SIZE;
  e.form = kind === "accesorio" ? formOf(text, ifc.code, given(raw, "angle")?.value) : "";
  e.up = shape?.up;

  if (k.line) {
    const p = given(raw, "length"), n = p && toNumber(p.value), declared = p?.type === 0 && n > 0 ? n / 1000 : undefined, loose = !declared && n > 0 && dims ? [n, n / 1000].find(v => v <= Math.hypot(...dims) * 1.05) : undefined;
    const told = declared ?? loose, seen = told && shape?.options.find(v => Math.abs(v - told) <= Math.max(0.05, 0.05 * told)) || shape?.length;
    e.length = told ?? seen ?? (dims ? Math.hypot(...dims) : undefined);
    e.check = told ? !seen ? "dato" : Math.abs(told - seen) > Math.max(0.05, 0.05 * told) ? "difiere" : "igual" : seen ? "calculada" : e.length ? "estimada" : "";
    e.lengthSeen = seen;
    if (k.sheet && sizes[0]) e.area = e.length * (sizes[0].d ? Math.PI * sizes[0].d : 2 * (sizes[0].w + sizes[0].h)) / 1000;
  }
  e.count = 1;
  return e;
}

// ---- Pisos ----
// Un tramo vertical se reparte entre los pisos que cruza. levels: [{ name, z }] del mismo modelo, con los niveles en uso.
function floorsOf(e, levels) {
  const b = e.box3;
  if (!b || !(levels?.length > 1) || !(e.length > 0) || b.max[2] - b.min[2] < 0.9 * e.length) return [{ floor: e.floor, f: 1 }];
  const lo = b.min[2], hi = b.max[2], cuts = levels.slice(1).map(l => l.z).filter(z => z > lo + 0.3 && z < hi - 0.3), at = [lo, ...cuts, hi];
  if (!cuts.length) return [{ floor: e.floor, f: 1 }];
  return at.slice(1).map((z, i) => ({ floor: (levels.findLast(l => l.z <= at[i] + 0.31) || levels[0]).name, f: (z - at[i]) / (hi - lo) }));
}
// De los niveles de un modelo, los que tienen elementos. Si dos están a menos de 1,50 m, queda el que tiene más.
function usedLevels(levels, elements) {
  const count = Map.groupBy(elements, e => e.floor), out = [];
  for (const l of levels.filter(l => count.has(l.name)).sort((a, b) => a.z - b.z)) {
    const last = out.at(-1);
    if (last && l.z - last.z < 1.5) { if (count.get(l.name).length > count.get(last.name).length) out[out.length - 1] = l; } else out.push(l);
  }
  return out;
}
function floorOrderNet(elements, levels) {
  const z = new Map(); for (const l of levels) if (!z.has(l.name)) z.set(l.name, l.z);
  for (const [floor, own] of Map.groupBy(elements.filter(e => e.box3), e => e.floor)) if (!z.has(floor)) z.set(floor, median(own.map(e => e.box3.min[2])));
  const at = f => f === NO_FLOOR ? Infinity : z.get(f) ?? 1e9;
  return (a, b) => (at(a) - at(b)) || a.localeCompare(b, "es", { numeric: true });
}

// portions: [{ e, f, floor }]. Las longitudes solo se suman entre elementos que se miden en metros.
function totalsNet(portions) {
  const lines = portions.filter(p => EK[p.e.kind].line), sum = q => lines.reduce((t, p) => t + (p.e[q] || 0) * p.f, 0);
  return { count: new Set(portions.map(p => p.e)).size, points: new Set(portions.filter(p => !EK[p.e.kind].line).map(p => p.e)).size, length: lines.length ? sum("length") : undefined, area: lines.some(p => p.e.area) ? sum("area") : undefined, approx: lines.some(p => p.e.check === "estimada") };
}
const measureOf = (portions, unit) => unit === "m" ? totalsNet(portions).length || 0 : unit === "m2" ? totalsNet(portions).area || 0 : totalsNet(portions).count;

function missingNet(e) {
  const k = EK[e.kind], out = [];
  if (e.kind === "otro") out.push("grupo");
  if (NET[e.net].vague) out.push(e.disc === "otra" ? "disciplina" : "red");
  if (k.sized && !e.sizes.length) out.push("diámetro");
  if (k.line && !(e.length > 0)) out.push("longitud");
  if ((k.line || k.sized) && e.kind !== "aislamiento" && e.material === NO_MATERIAL && e.family === NO_MATERIAL) out.push("material");
  if (e.floor === NO_FLOOR) out.push("piso");
  return out;
}

const middle = e => e.body?.c || e.box3.min.map((q, k) => (q + e.box3.max[k]) / 2);
function alertsNet(elements, split = [], implied = [], joined = [], rules = {}) {
  const out = [], add = (level, title, help, list) => { if (list.length) out.push({ level, title, help, elements: list, count: list.length }); }, lacks = w => elements.filter(e => missingNet(e).includes(w));
  add("alta", "Por clasificar", "No se reconoció qué son. Asígnales un grupo en «Explorar».", lacks("grupo"));
  add("alta", "Sin disciplina", "Ni el sistema, ni el nombre, ni el modelo dicen a qué red pertenecen. Asígnalas en «Redes reconocidas».", lacks("disciplina"));
  add("alta", "Tramos sin diámetro o sección", "Se miden en metros, pero no se pueden presupuestar por diámetro.", lacks("diámetro").filter(e => EK[e.kind].line));
  add("alta", "Sin longitud", "No suman metros: el modelo no trae el dato ni la forma.", lacks("longitud"));
  add("alta", "La longitud declarada no coincide con la forma", "Difieren más de 5 % y de 5 cm. Se usó la declarada.", elements.filter(e => e.check === "difiere"));
  const same = Map.groupBy(elements.filter(e => e.box3), e => [e.typeKey, ...e.box3.min, ...e.box3.max].map(v => typeof v === "number" ? Math.round(v * 200) : v).join());
  add("alta", "Posibles duplicados", "Elementos del mismo tipo que ocupan exactamente el mismo espacio. Se están sumando todos.", [...same.values()].filter(l => l.length > 1).flat());
  for (const [disc, own] of Map.groupBy(elements, e => e.disc)) {
    const tubes = own.filter(e => /^(tuberia|ducto)$/.test(e.kind));
    if (tubes.length > 5 && !own.some(e => e.kind === "accesorio")) add("alta", `${DISC[disc].name}: hay tubería, pero ningún accesorio`, "Codos, tees y uniones no están modelados o no se exportaron. Hay que presupuestarlos aparte.", tubes);
  }
  const twins = [...Map.groupBy(elements.filter(e => e.kind === "equipo" && (e.body || e.box3)), e => e.typeKey).values()].flatMap(l => l.filter(e => l.some(o => o.modelId !== e.modelId && Math.hypot(...middle(e).map((q, k) => q - middle(o)[k])) < 0.5)));
  add("alta", "Equipos repetidos en dos modelos", "El mismo equipo está en el mismo sitio en dos modelos, por ejemplo un calentador en gas y en agua. Se cuenta en cada uno: presupuéstalo una sola vez.", twins);
  add("alta", "Cambios de diámetro sin reducción modelada", "Los tubos conectados tienen diámetros distintos y no hay buje. Están en «Lo que falta por modelar», sin sumarse a lo modelado.", [...new Set(implied.filter(x => /reducción/i.test(x.what)).flatMap(x => x.elements))]);
  add("media", "El diámetro del accesorio no coincide con sus tubos", "Se respetó el que declara el accesorio.", elements.filter(e => e.clash));
  add("media", "Reducciones con una sola boca conocida", "Aparecen como «2\" x ?»: solo se encontró un tubo conectado.", elements.filter(e => e.half));
  add("media", "El material no corresponde al tipo", "El nombre del tipo dice una cosa y el material otra. En la materialidad mandó el nombre.", elements.filter(e => e.madeOf));
  add("media", "Accesorios de otro material que sus tubos", "Su nombre dice una materialidad y todos sus tubos otra. En la materialidad mandaron los tubos.", elements.filter(e => e.familyWas));
  // Pendiente mínima de los desagües horizontales: 21, 10 y 5 mm por metro según el diámetro (NTC 1500:2023, tabla 8.4.1).
  const slope = e => Math.abs(e.b[2] - e.a[2]) / Math.max(1e-6, Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]));
  add("media", "Desagües con menos pendiente que la mínima", "NTC 1500:2023, tabla 8.4.1: 21 mm por metro hasta 2 1/2\", 10 de 3\" a 6\" y 5 desde 8\". Tramos de más de 50 cm, con 10 % de holgura. Puede ser que se modelaron planos.", elements.filter(e => e.kind === "tuberia" && /^(residual|lluvia|desague)$/.test(e.net) && e.a && e.size && e.length > 0.5 && slope(e) < 1 && slope(e) < (e.size < 70 ? 0.021 : e.size < 180 ? 0.01 : 0.005) * 0.9));
  add("alta", "Desagües que se reducen aguas abajo", "NTC 1500:2023, 8.4.4 y 12.1.5: el diámetro no se reduce en el sentido del flujo. El sentido sale de la pendiente modelada; donde todo está plano no se puede comprobar.", rules.shrink || []);
  add("media", "Tees de desagüe acostadas", "NTC 1500:2023, tabla 8.6.3: la tee sanitaria solo sirve para pasar de horizontal a vertical. En horizontal va una yee.", rules.tee || []);
  add("media", "Codos de 90° horizontales en desagües de más de 2\"", "NTC 1500:2023, tabla 8.6.3: entre tramos horizontales, el codo corto solo se admite en desagües de aparato de hasta 2\". Usa dos de 45° o una curva abierta. Si el tuyo es de radio largo y el nombre no lo dice, descártalo.", rules.elbow || []);
  add("media", "Giros de desagüe sin punto de limpieza cerca", "NTC 1500:2023, 8.8.1.4: giros horizontales de más de 45° sin un tapón, registro o caja de inspección a menos de 12,2 m en línea recta. Un sifón removible también puede servir y aquí no se cuenta.", rules.turn || []);
  add("media", "Desagües largos sin punto de limpieza", "NTC 1500:2023, 8.8.1.1: recorridos horizontales de más de 30,5 m en los que no se encontró ningún tapón, registro ni caja de inspección.", rules.far || []);
  add("media", "Ductos de telecomunicaciones de más de 90 m", "ANSI/TIA-568.0-E: el enlace permanente horizontal en cobre no pasa de 90 m. Se mide el recorrido continuo entre cajas. Que un tramo no salga aquí no prueba que el enlace completo cumpla.", rules.telecom || []);
  add("baja", "Pisos unidos", "Tenían nombres distintos en cada modelo, el mismo número y la misma altura.", joined);
  add("media", "Diámetro estimado por la forma", "El modelo no dice el diámetro nominal. Se dedujo del diámetro exterior; compruébalo.", elements.filter(e => e.guessed));
  add("media", "Diámetro que no está en el catálogo", "Su material se vende en pulgadas, pero la medida exterior no corresponde a ningún diámetro comercial. Revisa el tipo en el modelo.", elements.filter(e => e.sizeSource === "Diámetro exterior de la forma"));
  add("media", "Red sin precisar", "Se reconoce la disciplina, pero no si es, por ejemplo, agua fría o caliente. Precísala en «Redes reconocidas».", lacks("red"));
  add("media", "Accesorios y válvulas sin diámetro", "No declaran diámetro y no se encontró ningún tubo conectado.", lacks("diámetro").filter(e => !EK[e.kind].line));
  add("media", "Sin material", "Ni el modelo ni el nombre dicen el material.", lacks("material"));
  add("media", "Longitudes estimadas", "No hay dato ni forma: se usó la diagonal de la caja que ocupa el tramo.", elements.filter(e => e.check === "estimada"));
  add("media", "Sin piso", "El modelo no los relaciona con ningún nivel.", lacks("piso"));
  add("baja", "Tramos verticales repartidos por piso", "Cruzan varios pisos: su longitud se repartió según la altura de cada nivel. Como unidad, cada tramo se cuenta en todos los pisos que cruza y una sola vez en el total.", split);
  return out;
}
