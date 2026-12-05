# MIB-Collection

Библиотека SNMP MIB, разложенная по производителям: одна папка — один производитель (или семейство ОС производителя).

## Состав

- **8277 файлов, 421 папка, ~590 МБ** (сборка 2026-12-06).
- Источники:
  - [netdisco/netdisco-mibs](https://github.com/netdisco/netdisco-mibs) 4.065, коммит `e817a0a` — 4896 файлов. Взят за основу: курируемый набор, у основных производителей полнее (Cisco и др.).
  - [librenms/librenms](https://github.com/librenms/librenms) `mibs/`, коммит `aef0034` (2026-12-05) — добавлено 3381 файл, которых нет в Netdisco; ещё 159 файлов Netdisco заменены более новыми версиями из LibreNMS (по `LAST-UPDATED`).
- `Keenetic/` — MIB, выгруженные из MIB Browser вручную.

## Общие (не привязанные к производителю) MIB

| Папка | Что там |
|---|---|
| `rfc/` | стандартные IETF/IANA MIB (из Netdisco) |
| `net-snmp/` | NET-SNMP / UCD-SNMP |
| `common/` | общие MIB из корня `mibs/` LibreNMS, которых нет в `rfc/` и `net-snmp/` |

Модули из производительской папки обычно импортируют `SNMPv2-SMI`, `SNMPv2-TC`, `IF-MIB` и т. п. — подключайте вместе с ней `rfc/` (и при необходимости `common/`).

## Как собиралось

Скрипт [`merge.py`](merge.py) читает оба архива GitHub напрямую и:

1. берёт Netdisco целиком, кроме `EXTRAS/` и служебных файлов;
2. сопоставляет папки LibreNMS с папками Netdisco без учёта регистра и знаков (`D-Link` = `d-link`); папки-ОС сводятся к производителю: `comware` → `h3c`, `arubaos`/`arubaos-cx` → `aruba`, `awplus` → `allied`, `screenos` → `netscreen`, `paloaltonetworks` → `paloalto`, `eltexmes2xxx` → `eltex`, `hpmsm` → `colubris`, `apc-cpdu` → `apc`, `xirrus_aos` → `xirrus`, `dlink_dgs1250` → `d-link`;
3. файл LibreNMS пропускается, если в той же папке уже есть такой же файл или модуль с тем же именем (`... DEFINITIONS ::= BEGIN`); если у версии LibreNMS `LAST-UPDATED` новее — она заменяет файл Netdisco.

Пересборка:

```
curl -L -o netdisco.tar.gz https://codeload.github.com/netdisco/netdisco-mibs/tar.gz/<commit>
curl -L -o librenms.tar.gz https://codeload.github.com/librenms/librenms/tar.gz/<commit>
python merge.py netdisco.tar.gz librenms.tar.gz <папка> report.json
```

## Известные особенности

- Некоторые модули есть в нескольких папках родственных производителей (`cabletron`/`enterasys`, `brocade`/`foundry`, `alcatel`/`nokia`, `cisco`/`ciscosb` и т. п.) — так их раскладывают сами источники.
- Крупнейший файл — `metaswitch/METASWITCH-MIB` (48 МБ).
- MIB — материалы производителей, распространяются на их условиях; здесь собраны из открытых репозиториев Netdisco и LibreNMS.
- README и скрипт лежат в `.github/`: файлы с точкой в начале имени MIB Browser не синхронизирует.
