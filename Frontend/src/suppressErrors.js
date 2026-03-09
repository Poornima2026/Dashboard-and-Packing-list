
/**
 * Aggressively suppress ResizeObserver loop errors that trigger the React Error Overlay
 */
(function () {
    if (typeof window === 'undefined') return;

    const RESIZE_OBSERVER_ERROR_MSGS = [
        'ResizeObserver loop limit exceeded',
        'ResizeObserver loop completed with undelivered notifications'
    ];

    const isResizeError = (msg) => {
        if (!msg) return false;
        const stringMsg = String(msg.message || msg || '');
        return RESIZE_OBSERVER_ERROR_MSGS.some(m => stringMsg.includes(m));
    };

    // 1. Monitor window error events (Capture phase)
    window.addEventListener('error', (e) => {
        if (isResizeError(e)) {
            e.stopImmediatePropagation();
            e.stopPropagation();
            e.preventDefault();
        }
    }, true);

    // 2. Monitor unhandled promise rejections
    window.addEventListener('unhandledrejection', (e) => {
        if (isResizeError(e.reason)) {
            e.stopImmediatePropagation();
            e.stopPropagation();
            e.preventDefault();
        }
    }, true);

    // 3. Patch window.onerror
    const prevOnError = window.onerror;
    window.onerror = function (msg, url, line, col, error) {
        if (isResizeError(msg) || isResizeError(error)) return true;
        if (prevOnError) return prevOnError.apply(this, arguments);
        return false;
    };

    // 4. Patch console.error to avoid overlay triggers from some libraries
    const prevConsoleError = console.error;
    console.error = function () {
        if (arguments[0] && isResizeError(arguments[0])) return;
        prevConsoleError.apply(console, arguments);
    };

    // 5. Patch native ResizeObserver to catch errors at the source
    if (window.ResizeObserver) {
        const NativeResizeObserver = window.ResizeObserver;
        window.ResizeObserver = class extends NativeResizeObserver {
            constructor(callback) {
                super((entries, observer) => {
                    try {
                        callback(entries, observer);
                    } catch (e) {
                        if (!isResizeError(e)) throw e;
                        // Else suppressed
                    }
                });
            }
        };
    }
})();
