# Сторонние компоненты / Third-party notices

Ниже — перечень основных компонентов, упомянутых в `package.json`, скриптах запуска и сервере ASCII Studio. Они не становятся собственностью автора ASCII Studio и сохраняют свои лицензии. Ссылки ведут к официальным проектам; точные условия следует проверять для фактически установленных версий.

| Компонент | Назначение | Основная лицензия / сведения |
| --- | --- | --- |
| [Electron](https://github.com/electron/electron) | Приложение для ПК | [MIT](https://github.com/electron/electron/blob/main/LICENSE); также лицензии Chromium и других компонентов |
| [electron-builder](https://github.com/electron-userland/electron-builder) | Сборка установщиков | [MIT](https://github.com/electron-userland/electron-builder/blob/master/LICENSE) |
| [Capacitor](https://github.com/ionic-team/capacitor) (`core`, `android`, `ios`, `cli`) | Мобильная сборка | MIT, см. [лицензию core](https://github.com/ionic-team/capacitor/blob/main/core/LICENSE) и файлы соответствующих пакетов |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Получение видео | [Unlicense](https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE); некоторые сборки включают компоненты под другими лицензиями |
| [yt-dlp-ejs](https://github.com/yt-dlp/ejs) | JavaScript-компонент загрузчика | [Unlicense](https://github.com/yt-dlp/ejs/blob/main/LICENSE); готовые wheels также включают ISC и MIT (meriyah и astring) |
| [Python](https://www.python.org/) | Локальный сервер | [PSF License и другие уведомления](https://docs.python.org/3/license.html) |
| [Deno](https://github.com/denoland/deno) | JavaScript runtime | [MIT](https://github.com/denoland/deno/blob/main/LICENSE.md) и уведомления зависимостей |
| [Node.js](https://github.com/nodejs/node) | Альтернативный runtime / сборка | [MIT и сторонние уведомления](https://github.com/nodejs/node/blob/main/LICENSE) |

## При публикации готовых сборок

Этот список — справочник прямых компонентов, а не исчерпывающий лицензионный аудит или замена обязательных уведомлений. В исходном архиве нет установленных npm/Python-пакетов и внешних runtime. Перед выпуском EXE, DMG, APK, IPA или комплекта с зависимостями проверьте версии, транзитивные зависимости и лицензии каждого включённого компонента; приложите требуемые полные тексты лицензий, copyright notices и соответствующий исходный код в случаях, предусмотренных лицензиями. Сохраните лицензии, поставляемые Electron и Chromium. Проверяйте также происхождение сторонних изображений и других материалов, если добавляете их.
