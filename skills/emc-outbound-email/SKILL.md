---
name: emc-outbound-email
description: "Correo saliente de la plataforma: cola outbound_messages, campañas de invitación por lotes, idempotencia, lista de exclusión, topes y rampa de calentamiento, cuentas de envío (Gmail API o SMTP), Reply-To, recordatorios N1 y N2. Úsala siempre que escribas o cambies código que envíe, programe o clasifique un correo, que toque suppression_list, do_not_contact o sender_accounts, o cuando se hable de entregabilidad, DNS, SPF, DKIM o DMARC."
---

# Correo saliente

Fuente: `05` AF-06, AF-07, AF-08, AF-15; `02` §4.5, §8, §11, §12; `07` §5; `06` R4, R5; propuesta M-04.

## Reglas

1. Todo envío sale de la cola `outbound_messages` y lo ejecuta el worker. Ningún endpoint envía directamente.
2. **Idempotencia:** campañas `{campana}:{empresa}:{plantilla}`; nutrición `N1:{lead}:{stand}`. Un reintento nunca duplica.
3. **Texto plano, sin adjuntos y sin píxel de seguimiento** (no se mide apertura). Excepción: los documentos aprobados que envía el ejecutivo (AF-08).
4. `Reply-To` = correo público del ejecutivo (P4). Firma con los datos del ejecutivo y frase de baja.
5. **Exclusión:** antes de encolar y **otra vez antes de enviar**, comprobar `do_not_contact = false` y ausencia en `suppression_list`. Quien responde «NO ENVIAR» o similar entra a la lista (AF-15, lo registra el ejecutivo). Intocable.
6. Segmento elegible: estado Prospecto, correo válido, sin exclusión, sin invitación previa de esa campaña.
7. Programación: dentro de la ventana laboral, lotes de 8–12 con separación aleatoria de 20–40 minutos, respetando el tope diario de la cuenta y la rampa de calentamiento. Los valores son configurables (`outreach.defaults`); no los fijes en el código.
8. Ejecución cada minuto: `FOR UPDATE SKIP LOCKED`; 3 reintentos con retroceso; luego `fallido`.
9. **Freno automático:** 5 fallos duros seguidos (propuesta) o tope diario superado → campaña `pausada` y aviso al administrador.
10. N2 (seguimiento) es opcional, único por empresa, tras 5–7 días sin actividad.

## Cuentas de envío

- Proveedor `gmail_api` o `smtp`; credenciales cifradas (Fernet) con clave en el entorno; nunca visibles en pantalla.
- El buzón del dominio aún no existe (P22); las pruebas usan Mailpit en local o una cuenta Gmail gratuita (nunca a clientes reales).
- Propuesta M-04 (no implementada hasta aprobarse): buzón en el dominio, SPF, DKIM y DMARC en el DNS de Hostinger, y preferir SMTP con contraseña de aplicación frente a un OAuth en modo de prueba (sus tokens pueden caducar a los 7 días; verificar).

## Fuera de la v1

Lectura de rebotes (R4), push y Telegram (R3), reportes por correo (R5). No los implementes.

## Pruebas

Idempotencia con dos ejecuciones; exclusión comprobada en dos momentos (se agrega a la lista entre el encolado y el envío → no sale); tope diario; freno automático; reintentos y paso a `fallido`; `Reply-To` correcto; ningún adjunto ni imagen remota en campañas; N1 una sola vez por lead y stand.
