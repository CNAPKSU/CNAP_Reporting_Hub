/* Thread emails on the Community thread pages (MW 2026-12-16).

   The pages call hubThreadPref, hubThreadMsg and hubToast, which lived only in the design prototype's hubchrome.js,
   so in the Hub choosing an email setting did nothing and Follow showed no confirmation. They live here now.

   Each Follow button's hover words follow the email setting you chose under "Your thread emails". They used to say
   "one email a day" whatever you had picked. Prototype: the setting is kept in this browser only, and nothing is sent. */
(function () {
  var LAB = { daily: 'one email a day', weekly: 'one email a week', mine: 'emails only about your own questions', none: 'no emails' };
  var THREADS = '/community/threads/#th-mail';

  if (!window.hubToast) {
    var st = document.createElement('style');
    st.textContent = '.hub-toast{position:fixed;left:50%;bottom:calc(24px + env(safe-area-inset-bottom,0px));z-index:1001;max-width:min(460px,calc(100vw - 32px));padding:12px 16px 12px 14px;border-radius:12px;background:#22132f;color:#fff;'
      + 'font:500 14.5px/21px "Inter Hub","Inter",system-ui,-apple-system,"Segoe UI",sans-serif;box-shadow:0 16px 36px -14px rgba(20,11,26,.6),0 0 0 1px rgba(255,255,255,.12);'
      + 'display:flex;gap:10px;align-items:flex-start;transform:translate(-50%,12px);opacity:0;transition:opacity .18s ease,transform .18s ease}'
      + '.hub-toast.on{opacity:1;transform:translate(-50%,0)}.hub-toast b{font-weight:700}'
      + '.hub-toast svg{flex:none;width:18px;height:18px;margin-top:1px;fill:none;stroke:#d4bdf6;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}'
      + '@media (prefers-reduced-motion:reduce){.hub-toast{transition:none}}';
    document.head.appendChild(st);
    var el = document.createElement('div'); el.className = 'hub-toast'; el.setAttribute('role', 'status'); el.setAttribute('aria-live', 'polite');
    var t = 0;
    window.hubToast = function (html) {
      if (!el.parentNode) document.body.appendChild(el);
      el.innerHTML = '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M4 9.5l3.2 3L14 5.5"/></svg><span>' + html + '</span>';
      el.classList.remove('on'); void el.offsetWidth; el.classList.add('on');
      clearTimeout(t); t = setTimeout(function () { el.classList.remove('on'); }, 4200);
    };
  }

  function followWords(p) {
    if (p === 'daily') return 'Follow this thread to get one email a day when it has new replies.';
    if (p === 'weekly') return 'Follow this thread to get a weekly summary when it has new replies.';
    if (p === 'mine') return 'Follow this thread to see its new replies on your Home page. Your email setting is “Only my own questions,” so it won’t email you.';
    return 'Follow this thread to see its new replies on your Home page. Your email setting is “No emails.”';
  }
  /* A thread you already follow says so, and how you'll hear about it (MW 2026-12-16) */
  function followingWords(p) {
    if (p === 'daily') return 'You follow this thread: one email a day when it has new replies. Click to unfollow.';
    if (p === 'weekly') return 'You follow this thread: a weekly summary when it has new replies. Click to unfollow.';
    if (p === 'mine') return 'You follow this thread. New replies show on your Home page. Your email setting is “Only my own questions,” so it won’t email you. Click to unfollow.';
    return 'You follow this thread. New replies show on your Home page. Your email setting is “No emails.” Click to unfollow.';
  }
  function syncFollow() {
    var p = window.hubThreadPref();
    [].slice.call(document.querySelectorAll('.th-fol')).forEach(function (b) {
      b.removeAttribute('title');           /* bubbles.js shows data-bubble; set it directly so it is never stale */
      b.setAttribute('data-bubble', b.getAttribute('aria-pressed') === 'true' ? followingWords(p) : followWords(p));
    });
  }
  /* after Follow or Unfollow, the words follow the button */
  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('.th-fol')) setTimeout(syncFollow, 0);
  });

  window.hubThreadPref = function (v) {
    var p;
    try { if (v) localStorage.setItem('hub-thread-mail', v); p = localStorage.getItem('hub-thread-mail') || 'weekly'; } catch (e) { p = v || 'weekly'; }
    if (v) syncFollow();
    return p;
  };
  var CH = ' <a href="' + THREADS + '" style="color:#d4bdf6;text-decoration:underline;text-underline-offset:3px">Change</a>';
  window.hubThreadMsg = function (kind) {
    var p = window.hubThreadPref(), l = LAB[p];
    var tail = p === 'none' ? ' You chose no emails, so please check Threads for replies.' : p === 'mine' ? ' You chose emails only about your own questions, so this thread won’t email you.' : ' You’ll hear about new replies in ' + l + ', and they show on your Home page.';
    if (kind === 'follow') return '<b>Following.</b>' + tail + CH;
    if (kind === 'unfollow') return '<b>Unfollowed.</b> You won’t hear about new replies to this thread.';
    if (kind === 'reply') return '<b>Your reply is posted.</b> You now follow this thread.' + tail + CH;
    if (kind === 'post') return '<b>Your thread is posted.</b> ' + (p === 'none' ? 'You chose no emails, so please check Threads for replies.' : 'We’ll email you when someone first replies' + (p === 'daily' || p === 'weekly' ? ', then ' + l + ' after that.' : '.')) + CH;
    if (kind === 'saved') return '<b>Saved.</b> ' + (p === 'none' ? 'No thread emails. New replies still show on your Home page.' : 'You’ll get ' + l + '. The first reply to your own question still comes right away.') + ' In the prototype, nothing is sent.';
    return '';
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', syncFollow); else syncFollow();
})();
