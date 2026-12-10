# MIB-Collection

Библиотека SNMP MIB, разложенная по производителям: одна папка — один производитель (или семейство ОС производителя).

## Состав

- **15 869 файлов, 844 папки, ~985 МБ** (сборка 2026-12-06, дополнение 2026-12-10).
- Источники:
  - [netdisco/netdisco-mibs](https://github.com/netdisco/netdisco-mibs) 4.065, коммит `e817a0a` — 4896 файлов. Взят за основу: курируемый набор, у основных производителей полнее (Cisco и др.).
  - [librenms/librenms](https://github.com/librenms/librenms) `mibs/`, коммит `aef0034` (2026-12-05) — добавлено 3381 файл, которых нет в Netdisco; ещё 159 файлов Netdisco заменены более новыми версиями из LibreNMS (по `LAST-UPDATED`).
- Дополнение 2026-12-10 — 7586 модулей, которых не было ни в одной папке (сравнение по имени модуля):
  - [cisco/cisco-mibs](https://github.com/cisco/cisco-mibs) `v2/` и `v1/`, коммит `7ef6a5a` — 522 модуля в `cisco/`, ещё 3 файла заменены более новыми;
  - [lextudio/mibs.pysnmp.com](https://github.com/lextudio/mibs.pysnmp.com) `asn1/`, коммит `ed4067e` — 5842;
  - [MizaruIT/MIBS](https://github.com/MizaruIT/MIBS) `ASN1-FORMAT/`, коммит `38e88f6` — 1222.
- `Keenetic/` — MIB, выгруженные из MIB Browser вручную (папка с заглавной буквы, поэтому в GitHub она в начале списка).

## Общие (не привязанные к производителю) MIB

| Папка | Что там |
|---|---|
| `rfc/` | стандартные IETF/IANA MIB (из Netdisco) |
| `net-snmp/` | NET-SNMP / UCD-SNMP |
| `common/` | общие MIB из корня `mibs/` LibreNMS, которых нет в `rfc/` и `net-snmp/`, и стандартные модули из дополнения 2026-12-10 |
| `unsorted/` | модули дополнения, производителя которых определить не удалось |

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

### Дополнение (скрипт [`addmore.py`](addmore.py))

Два последних источника — плоские списки файлов без производителей, поэтому папка подбирается автоматически, по порядку:

1. первое слово имени модуля совпадает с существующей папкой (`ZYXEL-…` → `zyxel`) или с известным синонимом (`CTRON` → `cabletron`, `BIANCA` → `bintec`, `Wellfleet` → `nortel`, `H3C` → `h3c`…) — 2199;
2. номер предприятия (`enterprises N`) из дерева OID → организация по [реестру IANA](https://www.iana.org/assignments/enterprise-numbers.txt) → существующая папка, если название совпадает — 1718;
3. номер предприятия, большинство файлов которого уже лежит в одной папке — 497;
4. новая папка по названию организации из реестра IANA (`paradyne`, `lucent`, `sun-microsystems`…) — 2331 файл, 422 новые папки;
5. модуль только в стандартных ветках (mib-2, experimental) — `common/`, 242;
6. не удалось определить — `unsorted/`, 77.

Раскладка автоматическая: отдельные модули могут лежать у бывшего владельца или покупателя производителя (Unisphere → `juniper`, Fore → `adva` и т. п.).

## Известные особенности

- Некоторые модули есть в нескольких папках родственных производителей (`cabletron`/`enterasys`, `brocade`/`foundry`, `alcatel`/`nokia`, `cisco`/`ciscosb` и т. п.) — так их раскладывают сами источники.
- Крупнейший файл — `metaswitch/METASWITCH-MIB` (48 МБ).
- MIB — материалы производителей, распространяются на их условиях; здесь собраны из открытых репозиториев (Netdisco, LibreNMS, cisco-mibs, mibs.pysnmp.com, MizaruIT/MIBS).
- README и скрипт лежат в `.github/`: файлы с точкой в начале имени MIB Browser не синхронизирует.
