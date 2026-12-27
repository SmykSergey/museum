/* Поведение стола, общее для всех страниц.
 *
 * 1. Если стола никто не касается IDLE_MS, возвращаемся на заставку.
 * 2. Заставка сама перезагружается раз в RELOAD_MS — так на экран попадает
 *    новая версия, скачанная в фоне. Посетителя обновление не прерывает.
 */
(function () {
    'use strict';

    var IDLE_MS = 3 * 60 * 1000;
    var RELOAD_MS = 5 * 60 * 1000;
    var EVENTS = ['pointerdown', 'touchstart', 'mousedown', 'wheel', 'keydown'];

    function onActivity(callback) {
        EVENTS.forEach(function (name) {
            window.addEventListener(name, callback, { capture: true, passive: true });
        });
    }

    // Внутри iframe (карта районов) касания не видны основной странице —
    // сообщаем ей о них.
    if (window.parent !== window) {
        onActivity(function () {
            window.parent.postMessage({ type: 'kioskActivity' }, '*');
        });
        return;
    }

    var home = new URL('index.html', document.currentScript.src);
    var isHome = window.location.pathname === home.pathname;
    var timer;

    function restart() {
        clearTimeout(timer);
        timer = setTimeout(function () {
            if (isHome) {
                window.location.reload();
            } else {
                window.location.replace(home.href);
            }
        }, isHome ? RELOAD_MS : IDLE_MS);
    }

    onActivity(restart);
    window.addEventListener('message', function (event) {
        if (event.data && event.data.type === 'kioskActivity') restart();
    });
    // страница могла вернуться из кэша браузера с остановленным таймером
    window.addEventListener('pageshow', restart);
    restart();
})();
