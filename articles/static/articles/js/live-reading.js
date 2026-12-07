// LEB_LIVE_READING_V1
(function() {
    document.addEventListener('DOMContentLoaded', function() {
        const containers = Array.from(document.querySelectorAll('.article-content, .book-reading-mode'));
        if (!containers.length) return;

        // מניעת עיבוד כפול במיכלים מקוננים
        const rootContainers = containers.filter(function(el) {
            return !containers.some(function(other) { return other !== el && other.contains(el); });
        });

        const MEASURE_DEFS = {
            etzba:   { label: 'אצבע',   kind: 'len', url: '/calculator/',        mst: 1.91,   rch: 2.0,    czi: 2.4 },
            tefach:  { label: 'טפח',    kind: 'len', url: '/calculator/',        mst: 7.6,    rch: 8.0,    czi: 9.6 },
            zeret:   { label: 'זרת',    kind: 'len', url: '/calculator/',        mst: 22.92,  rch: 24.0,   czi: 28.8 },
            amah:    { label: 'אמה',    kind: 'len', url: '/calculator/',        mst: 45.8,   rch: 48.0,   czi: 57.6 },
            mil:     { label: 'מיל',    kind: 'len', url: '/calculator/',        mst: 91600,  rch: 96000,  czi: 115200 },
            parsa:   { label: 'פרסה',   kind: 'len', url: '/calculator/',        mst: 366400, rch: 384000, czi: 460800 },
            kzayit:  { label: 'כזית',   kind: 'vol', url: '/volume-calculator/', mst: 25.0,   rch: 28.8,   czi: 50.0, note: 'לשיטת חצי כביצה (לשיטת שליש כביצה: כ\u05be17\u201333 סמ\"ק)' },
            beitza:  { label: 'כביצה',  kind: 'vol', url: '/volume-calculator/', mst: 50.0,   rch: 57.6,   czi: 100.0 },
            reviit:  { label: 'רביעית', kind: 'vol', url: '/volume-calculator/', mst: 75.0,   rch: 86.4,   czi: 150.0 },
            log:     { label: 'לוג',    kind: 'vol', url: '/volume-calculator/', mst: 300.0,  rch: 345.6,  czi: 600.0 },
            kav:     { label: 'קב',     kind: 'vol', url: '/volume-calculator/', mst: 1200.0, rch: 1382.4, czi: 2400.0 },
            seah:    { label: 'סאה',    kind: 'vol', url: '/volume-calculator/', mst: 7200.0, rch: 8294.4, czi: 14400.0 },
            pruta:   { label: 'פרוטה',  kind: 'wgt', url: '/weight-calculator/', mst: 0.0221, rch: 0.025,  czi: 0.026 },
            dinar:   { label: 'דינר',   kind: 'wgt', url: '/weight-calculator/', mst: 4.2432, rch: 4.8,    czi: 5.0 }
        };

        const UNIT_FORMS = {
            'אצבע': 'etzba', 'אצבעות': 'etzba',
            'טפח': 'tefach', 'טפחים': 'tefach',
            'זרת': 'zeret', 'זרתות': 'zeret',
            'אמה': 'amah', 'אמות': 'amah',
            'מיל': 'mil', 'מילין': 'mil',
            'פרסה': 'parsa', 'פרסאות': 'parsa',
            'כזית': 'kzayit', 'כזיתים': 'kzayit',
            'כביצה': 'beitza', 'כביצים': 'beitza',
            'רביעית': 'reviit', 'רביעיות': 'reviit',
            'לוג': 'log', 'לוגים': 'log', 'לוגין': 'log',
            'קב': 'kav', 'קבים': 'kav', 'קבין': 'kav',
            'סאה': 'seah', 'סאים': 'seah', 'סאין': 'seah',
            'פרוטה': 'pruta', 'פרוטות': 'pruta',
            'דינר': 'dinar', 'דינרים': 'dinar', 'דינרין': 'dinar'
        };

        const QTY_WORDS = {
            'חצי': 0.5, 'מחצית': 0.5, 'רבע': 0.25, 'שליש': 1 / 3,
            'אחד': 1, 'אחת': 1, 'שני': 2, 'שתי': 2, 'שניים': 2, 'שתיים': 2,
            'שלוש': 3, 'שלושה': 3, 'ארבע': 4, 'ארבעה': 4, 'חמש': 5, 'חמישה': 5,
            'שש': 6, 'שישה': 6, 'שבע': 7, 'שבעה': 7, 'שמונה': 8, 'תשע': 9, 'תשעה': 9,
            'עשר': 10, 'עשרה': 10, 'עשרים': 20, 'שלושים': 30, 'ארבעים': 40,
            'חמישים': 50, 'מאה': 100, 'מאתיים': 200, 'אלף': 1000, 'אלפיים': 2000
        };

        const HEB_NUM = {
            'א': 1, 'ב': 2, 'ג': 3, 'ד': 4, 'ה': 5, 'ו': 6, 'ז': 7, 'ח': 8, 'ט': 9,
            'י': 10, 'כ': 20, 'ל': 30, 'מ': 40, 'נ': 50, 'ס': 60, 'ע': 70, 'פ': 80, 'צ': 90
        };

        function parseQty(raw) {
            if (!raw) return 1;
            const s = raw.trim().replace(/^ו(?=[א-ת])/, '');
            if (/^\d+(?:\.\d+)?$/.test(s)) return parseFloat(s);
            if (QTY_WORDS[s]) return QTY_WORDS[s];
            const cleanG = s.replace(/['\u05F3]/g, '');
            if (cleanG.length === 1 && HEB_NUM[cleanG]) return HEB_NUM[cleanG];
            return 1;
        }

        function fmtNum(n, dec) {
            const rounded = Number(n.toFixed(dec));
            return rounded.toLocaleString('he-IL', { maximumFractionDigits: dec });
        }

        function fmtMeasureVal(val, kind) {
            if (kind === 'len') {
                if (val >= 100000) return fmtNum(val / 100000, 2) + ' ק"מ';
                if (val >= 100) return fmtNum(val / 100, 2) + ' מ\'';
                return fmtNum(val, 1) + ' ס"מ';
            }
            if (kind === 'vol') {
                if (val >= 1000) return fmtNum(val / 1000, 2) + ' ליטר';
                return fmtNum(val, 1) + ' סמ"ק';
            }
            if (val >= 1000) return fmtNum(val / 1000, 2) + ' ק"ג כסף';
            if (val < 1) return fmtNum(val, 3) + ' גרם כסף';
            return fmtNum(val, 2) + ' גרם כסף';
        }

        const qtyPattern = '(?:\\d+(?:\\.\\d+)?|ו?(?:חצי|מחצית|רבע|שליש|אחד|אחת|שני|שתי|שניים|שתיים|שלוש|שלושה|ארבע|ארבעה|חמש|חמישה|שש|שישה|שבע|שבעה|שמונה|תשע|תשעה|עשר|עשרה|עשרים|שלושים|ארבעים|חמישים|מאה|מאתיים|אלף|אלפיים)|[אבגדהוזחטיכלמנסעפצ][\'\u05F3])';
        const unitPattern = Object.keys(UNIT_FORMS).sort(function(a, b) { return b.length - a.length; }).join('|');
        const measureRegex = new RegExp('(?:(' + qtyPattern + ')\\s+)?([והבלמשכ]?)(?:' + unitPattern + ')', 'g');
        const unitExtractRegex = new RegExp('(' + unitPattern + ')$');
        const boundaryRe = /[\u05D0-\u05EA0-9"\'\u05F4\u05F3]/;

        // בועית צפה משותפת (מידות + ארמית)
        let popoverEl = null;
        let hideTimer = null;

        function ensurePopover() {
            if (!popoverEl) {
                popoverEl = document.createElement('div');
                popoverEl.className = 'lux-live-popover';
                popoverEl.setAttribute('role', 'tooltip');
                popoverEl.style.display = 'none';
                popoverEl.addEventListener('mouseenter', function() {
                    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
                });
                popoverEl.addEventListener('mouseleave', function() {
                    scheduleHide(180);
                });
                document.body.appendChild(popoverEl);
            }
            return popoverEl;
        }

        function hidePopoverNow() {
            if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
            if (popoverEl) {
                popoverEl.classList.remove('visible');
                popoverEl.style.display = 'none';
            }
        }

        function scheduleHide(delay) {
            if (hideTimer) clearTimeout(hideTimer);
            hideTimer = setTimeout(hidePopoverNow, delay || 200);
        }

        function showPopoverAt(rect, title, rows, note, linkText, linkHref) {
            if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
            const box = ensurePopover();
            while (box.firstChild) box.removeChild(box.firstChild);

            const titleRow = document.createElement('div');
            titleRow.className = 'lux-live-popover-title';
            const titleSpan = document.createElement('span');
            titleSpan.textContent = title;
            const closeBtn = document.createElement('button');
            closeBtn.type = 'button';
            closeBtn.className = 'lux-live-popover-close';
            closeBtn.setAttribute('aria-label', 'סגור חלונית');
            closeBtn.textContent = '\u00d7';
            closeBtn.addEventListener('click', hidePopoverNow);
            titleRow.appendChild(titleSpan);
            titleRow.appendChild(closeBtn);
            box.appendChild(titleRow);

            rows.forEach(function(rText) {
                const row = document.createElement('div');
                row.className = 'lux-live-popover-row';
                row.textContent = rText;
                box.appendChild(row);
            });

            if (note) {
                const noteEl = document.createElement('div');
                noteEl.className = 'lux-live-popover-note';
                noteEl.textContent = note;
                box.appendChild(noteEl);
            }

            if (linkText && linkHref) {
                const a = document.createElement('a');
                a.className = 'lux-live-popover-link';
                a.href = linkHref;
                a.textContent = linkText;
                box.appendChild(a);
            }

            box.style.display = 'block';
            box.style.visibility = 'hidden';
            const bw = box.offsetWidth || 260;
            const bh = box.offsetHeight || 110;
            let top = rect.top - bh - 10;
            if (top < 12) top = rect.bottom + 10;
            let left = rect.left + (rect.width / 2) - (bw / 2);
            left = Math.max(10, Math.min(window.innerWidth - bw - 10, left));
            box.style.top = top + 'px';
            box.style.left = left + 'px';
            box.style.visibility = 'visible';
            requestAnimationFrame(function() { box.classList.add('visible'); });
        }

        function openMeasurePopover(span) {
            const key = span.getAttribute('data-measure-key');
            const qty = parseFloat(span.getAttribute('data-measure-qty') || '1') || 1;
            const def = MEASURE_DEFS[key];
            if (!def) return;
            const qtyLbl = (qty === 1) ? ('מידת ' + def.label) : (fmtNum(qty, 2) + ' \u00d7 ' + def.label);
            const rows = [
                '\u2022 מידה של תורה: ' + fmtMeasureVal(def.mst * qty, def.kind),
                '\u2022 הגר\"ח נאה: ' + fmtMeasureVal(def.rch * qty, def.kind),
                '\u2022 חזון איש: ' + fmtMeasureVal(def.czi * qty, def.kind)
            ];
            showPopoverAt(
                span.getBoundingClientRect(),
                qtyLbl,
                rows,
                def.note || '',
                'למחשבון המידות \u2197',
                def.url
            );
        }

        const SKIP_TAGS = { SCRIPT: 1, STYLE: 1, A: 1, BUTTON: 1, INPUT: 1, TEXTAREA: 1, H1: 1, H2: 1, H3: 1, H4: 1, H5: 1, H6: 1, SUP: 1 };
        const KAV_PAGE_CTX_RE = /(?:^|[^\u05D0-\u05EA])(?:[והבלמשכ]{0,2}דף|עמוד|[והבלמשכ]{0,2}עמ['׳\u05F3])\s*$/;

        function getPrecedingMeasureContext(textNode, offset) {
            const before = textNode.nodeValue.substring(0, offset);
            if (before.trim().length > 0) return before;
            let prev = textNode.previousSibling;
            while (prev) {
                const txt = prev.textContent || '';
                if (txt.trim().length > 0) return txt + before;
                prev = prev.previousSibling;
            }
            return before;
        }

        function walkMeasures(node) {
            if (node.nodeType === 1) {
                if (SKIP_TAGS[node.nodeName] ||
                    node.classList.contains('lux-acronym') ||
                    node.classList.contains('lux-measure') ||
                    node.classList.contains('footnote-ref')) {
                    return;
                }
                let child = node.firstChild;
                while (child) {
                    const next = child.nextSibling;
                    walkMeasures(child);
                    child = next;
                }
            } else if (node.nodeType === 3) {
                const text = node.nodeValue;
                if (!text || text.length < 2) return;
                measureRegex.lastIndex = 0;
                let match;
                let lastIndex = 0;
                let hasMatch = false;
                const fragment = document.createDocumentFragment();

                while ((match = measureRegex.exec(text)) !== null) {
                    const full = match[0];
                    const start = match.index;
                    const end = start + full.length;
                    const prevCh = start > 0 ? text.charAt(start - 1) : '';
                    const nextCh = end < text.length ? text.charAt(end) : '';
                    if ((prevCh && boundaryRe.test(prevCh)) || (nextCh && boundaryRe.test(nextCh))) {
                        continue;
                    }
                    const uMatch = full.match(unitExtractRegex);
                    if (!uMatch) continue;
                    const unitWord = uMatch[1];
                    const unitKey = UNIT_FORMS[unitWord];
                    if (!unitKey) continue;

                    // מניעת כפילות כ' לפני כזית/כביצה
                    const pref = match[2] || '';
                    if ((unitKey === 'kzayit' || unitKey === 'beitza') && pref === 'כ') continue;

                    // מניעת זיהוי "קב" כמידת נפח כאשר היא באה אחרי "דף" / "עמ'" / "עמוד" (למשל "דף קב")
                    if (unitKey === 'kav' && unitWord === 'קב' && !match[1] && !pref) {
                        const prevCtx = getPrecedingMeasureContext(node, start);
                        if (KAV_PAGE_CTX_RE.test(prevCtx)) continue;
                    }

                    const qty = parseQty(match[1]);
                    hasMatch = true;
                    fragment.appendChild(document.createTextNode(text.substring(lastIndex, start)));

                    const span = document.createElement('span');
                    span.className = 'lux-measure';
                    span.setAttribute('tabindex', '0');
                    span.setAttribute('data-measure-key', unitKey);
                    span.setAttribute('data-measure-qty', String(qty));
                    span.textContent = full;
                    fragment.appendChild(span);

                    lastIndex = end;
                }

                if (hasMatch) {
                    fragment.appendChild(document.createTextNode(text.substring(lastIndex)));
                    node.parentNode.replaceChild(fragment, node);
                }
            }
        }

        function runMeasureScan() {
            rootContainers.forEach(function(area) {
                if (area.dataset.lebMeasuresDone) return;
                area.dataset.lebMeasuresDone = '1';
                walkMeasures(area);
            });
        }

        if (typeof window.requestIdleCallback === 'function') {
            window.requestIdleCallback(runMeasureScan, { timeout: 1200 });
        } else {
            setTimeout(runMeasureScan, 80);
        }

        // האזנה עדינה לריחוף / לחיצה על מידות חז"ל (Event Delegation)
        rootContainers.forEach(function(area) {
            area.addEventListener('mouseover', function(e) {
                const span = e.target.closest('.lux-measure');
                if (span) openMeasurePopover(span);
            });
            area.addEventListener('mouseout', function(e) {
                const span = e.target.closest('.lux-measure');
                if (span) scheduleHide(220);
            });
            area.addEventListener('focusin', function(e) {
                const span = e.target.closest('.lux-measure');
                if (span) openMeasurePopover(span);
            });
            area.addEventListener('click', function(e) {
                const span = e.target.closest('.lux-measure');
                if (span) {
                    e.stopPropagation();
                    openMeasurePopover(span);
                }
            });

            // לחיצה כפולה על מילה ארמית -> בועית תרגום עדינה (נפתחת רק אם קיים ערך ארמי מאומת)
            const aramaicCache = new Map();
            area.addEventListener('dblclick', function(e) {
                if (e.target.closest('a, button, input, textarea, .lux-acronym, .lux-measure, .footnote-ref')) {
                    return;
                }
                const sel = window.getSelection ? window.getSelection() : null;
                if (!sel || sel.rangeCount === 0) return;
                const raw = sel.toString().trim();
                const word = raw.replace(/^[^\u0590-\u05FF]+|[^\u0590-\u05FF]+$/g, '');
                if (!word || word.length < 2 || word.length > 20 || !/^[\u05D0-\u05EA"\'\u05F4\u05F3]+$/.test(word)) {
                    return;
                }
                const rect = sel.getRangeAt(0).getBoundingClientRect();
                if (!rect || (rect.width === 0 && rect.height === 0)) return;

                function renderAramaic(data) {
                    if (!data || data.direction_mismatch || !data.main_translation) return;
                    const mt = String(data.main_translation);
                    if (mt.indexOf('לא נמצא') !== -1 ||
                        mt.indexOf('אינו מופיע') !== -1 ||
                        mt.indexOf('אותרה במקורות התלמוד') !== -1) {
                        return;
                    }
                    const rows = ['תרגום: ' + mt];
                    const note = data.grammar_breakdown ? String(data.grammar_breakdown).slice(0, 120) : '';
                    showPopoverAt(
                        rect,
                        'ארמית: ' + word,
                        rows,
                        note,
                        'למתרגם הארמי המלא \u2197',
                        '/aramaic-translator/?q=' + encodeURIComponent(word)
                    );
                }

                if (aramaicCache.has(word)) {
                    renderAramaic(aramaicCache.get(word));
                    return;
                }

                fetch('/api/aramaic-translate/?q=' + encodeURIComponent(word) + '&dir=ar_to_he', {
                    headers: { 'Accept': 'application/json' }
                })
                    .then(function(r) { return r.ok ? r.json() : null; })
                    .then(function(data) {
                        aramaicCache.set(word, data);
                        renderAramaic(data);
                    })
                    .catch(function() {});
            });
        });

        document.addEventListener('click', function(e) {
            if (popoverEl && !popoverEl.contains(e.target) && !e.target.closest('.lux-measure')) {
                hidePopoverNow();
            }
        });
        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') hidePopoverNow();
        });
        window.addEventListener('scroll', hidePopoverNow, { passive: true });
    });
})();
