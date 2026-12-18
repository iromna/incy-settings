# Профили с автообновлением

Для импорта достаточно скопировать строку под названием профиля, вставить её в адресную строку браузера и подтвердить открытие INCY. После импорта рядом с профилем появится значок облака.

По умолчанию INCY проверяет обновления профиля раз в сутки. Рекомендуемый интервал – 12 часов (Источник обновлений → Частота обновления / Update source → Update frequency). Для GeoIP и GeoSite интервал задаётся отдельно в разделе геофайлов – 6 часов.

Если в источнике обновлений остался старый адрес файла в корне репозитория, необходимо заменить его на соответствующий URL из списка ниже, начиная с `https://`, и нажать «Обновить сейчас».

## Всё кроме РФ

```text
incy://autorouting/onadd/https://raw.githubusercontent.com/iromna/incy-settings/main/routing/json/ru-split.json
```

[⬇️ Установить](https://tinyurl.com/iromna-is-ru-split-auto)

## Всё

```text
incy://autorouting/onadd/https://raw.githubusercontent.com/iromna/incy-settings/main/routing/json/global.json
```

[⬇️ Установить](https://tinyurl.com/iromna-is-global-auto)

## Только заблокированное

```text
incy://autorouting/onadd/https://raw.githubusercontent.com/iromna/incy-settings/main/routing/json/ru-blocked-only.json
```

[⬇️ Установить](https://tinyurl.com/iromna-is-ru-blocked-only-auto)

[Все профили и настройки](../README.md#профили-маршрутизации)
