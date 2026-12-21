document.addEventListener('DOMContentLoaded', function() {
    const popup = document.createElement('div');
    popup.className = 'lux-footnote-popup';
    document.body.appendChild(popup);

    let activeLink = null;

    function resolveAnchorTarget(targetId) {
        if (!targetId) return null;
        const byId = document.getElementById(targetId);
        if (byId) return byId;
        try {
            return document.querySelector(`a[name="${CSS.escape(targetId)}"]`);
        } catch (err) {
            return document.querySelector(`a[name="${targetId}"]`);
        }
    }

    function resolveHighlightContainer(targetEl) {
        if (!targetEl) return null;
        const tag = targetEl.tagName.toLowerCase();
        if ((tag === 'a' || tag === 'span') && targetEl.parentElement) {
            const parentTag = targetEl.parentElement.tagName.toLowerCase();
            if (parentTag === 'p' || parentTag === 'li' || parentTag === 'div') {
                return targetEl.parentElement;
            }
        }
        return targetEl;
    }

    function scrollAndPulseTarget(targetEl, targetId) {
        if (!targetEl) return;
        const container = resolveHighlightContainer(targetEl);
        container.scrollIntoView({ behavior: 'smooth', block: 'center' });
        if (targetId && window.history && window.history.replaceState) {
            window.history.replaceState(null, '', '#' + targetId);
        }
        container.classList.remove('footnote-target-pulse');
        void container.offsetWidth;
        container.classList.add('footnote-target-pulse');
        if (typeof targetEl.focus === 'function') {
            if (!targetEl.hasAttribute('tabindex') && targetEl.tagName.toLowerCase() !== 'a') {
                targetEl.setAttribute('tabindex', '-1');
            }
            targetEl.focus({ preventScroll: true });
        }
    }

    function inspectLink(link) {
        const hrefVal = link.getAttribute('href') || '';
        const targetId = hrefVal.substring(1);
        if (!targetId) return null;
        const targetElement = resolveAnchorTarget(targetId);
        if (!targetElement) return null;

        const isFootnoteNav =
            link.classList.contains('footnote-ref') ||
            link.classList.contains('footnote-backref') ||
            /^(?:fn-(?:note|ref)-|footnote-|_?ftn|_?edn)/i.test(targetId);

        const isBackref =
            link.classList.contains('footnote-backref') ||
            /^(?:fn-ref-|footnote-ref-|_?ftnref|_?ednref)/i.test(targetId);

        return { targetId, targetElement, isFootnoteNav, isBackref };
    }

    function showPopup(link, targetElement) {
        const contentNode = resolveHighlightContainer(targetElement);
        const clone = contentNode.cloneNode(true);
        clone.querySelectorAll('a[href^="#"]').forEach(bl => bl.remove());
        const previewHtml = clone.innerHTML.trim();
        if (!previewHtml) return;

        popup.innerHTML = previewHtml;
        activeLink = link;

        const rect = link.getBoundingClientRect();
        let top = rect.top + window.scrollY - popup.offsetHeight - 15;
        let left = rect.left + window.scrollX + (rect.width / 2) - (popup.offsetWidth / 2);

        if (top < window.scrollY) {
            top = rect.bottom + window.scrollY + 15;
        }
        if (left < 10) left = 10;
        if (left + popup.offsetWidth > window.innerWidth - 10) {
            left = window.innerWidth - popup.offsetWidth - 10;
        }

        popup.style.top = top + 'px';
        popup.style.left = left + 'px';
        popup.classList.add('show');
    }

    function hidePopup() {
        popup.classList.remove('show');
        activeLink = null;
    }

    document.addEventListener('mouseover', (e) => {
        const link = e.target && e.target.closest ? e.target.closest('a[href^="#"]') : null;
        if (!link || link === activeLink) return;
        const info = inspectLink(link);
        if (!info || info.isBackref) return;
        showPopup(link, info.targetElement);
    });

    document.addEventListener('mouseout', (e) => {
        if (!activeLink) return;
        const link = e.target && e.target.closest ? e.target.closest('a[href^="#"]') : null;
        if (link === activeLink && (!e.relatedTarget || !activeLink.contains(e.relatedTarget))) {
            hidePopup();
        }
    });

    document.addEventListener('click', (e) => {
        const link = e.target && e.target.closest ? e.target.closest('a[href^="#"]') : null;
        if (link) {
            const info = inspectLink(link);
            if (info) {
                if (info.isFootnoteNav) {
                    e.preventDefault();
                    hidePopup();
                    scrollAndPulseTarget(info.targetElement, info.targetId);
                    return;
                }
                if (activeLink !== link) {
                    e.preventDefault();
                    showPopup(link, info.targetElement);
                } else {
                    hidePopup();
                }
                return;
            }
        }
        if (activeLink && !activeLink.contains(e.target) && !popup.contains(e.target)) {
            hidePopup();
        }
    });

    if (window.location.hash && window.location.hash.length > 1) {
        const initialId = decodeURIComponent(window.location.hash.substring(1));
        const initialTarget = resolveAnchorTarget(initialId);
        if (initialTarget && /^(?:fn-(?:note|ref)-|footnote-)/i.test(initialId)) {
            setTimeout(() => scrollAndPulseTarget(initialTarget, initialId), 150);
        }
    }

    window.addEventListener('scroll', () => {
        if (popup.classList.contains('show') && activeLink) {
            hidePopup();
        }
    }, { passive: true });
});
