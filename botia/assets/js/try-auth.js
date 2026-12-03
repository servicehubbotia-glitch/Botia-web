(() => {
  "use strict";

  const GOOGLE_CLIENT_ID =
    "888782651551-oqrtul7q13m1jt5rpma5q7s6d14v5623.apps.googleusercontent.com";

  const ACCESS_ENDPOINT =
  "https://check-user-access-halal-4c77i2y4pq-ew.a.run.app";

  const TOKEN_KEY = "botia_web_google_token";
  const UID_KEY = "botia_web_uid";

  let googleToken = "";
  let uid = "";

  const lang = () => BotiaRoutes.language;

  // Sign-in panel texts, one entry per site language. BOTIA "reads" labels: never "scan".
  const TEXTS = {
    en: {title: "Continue with Google", intro: "Sign in to use BOTIA.", checking: "Checking access…", denied: "You have reached your reading limit.", error: "BOTIA could not verify access. Try again."},
    es: {title: "Continuar con Google", intro: "Identifícate para usar BOTIA.", checking: "Comprobando acceso…", denied: "Has alcanzado tu límite de lecturas.", error: "No se ha podido comprobar el acceso. Inténtalo de nuevo."},
    ar: {title: "المتابعة باستخدام Google", intro: "سجّل الدخول لاستخدام BOTIA.", checking: "جارٍ التحقق من الوصول…", denied: "لقد بلغت الحد الأقصى لعدد القراءات.", error: "تعذّر التحقق من الوصول. حاول مرة أخرى."},
    de: {title: "Weiter mit Google", intro: "Melde dich an, um BOTIA zu nutzen.", checking: "Zugang wird geprüft…", denied: "Du hast dein Leselimit erreicht.", error: "Der Zugang konnte nicht geprüft werden. Versuche es erneut."},
    fr: {title: "Continuer avec Google", intro: "Connectez-vous pour utiliser BOTIA.", checking: "Vérification de l’accès…", denied: "Vous avez atteint votre limite de lectures.", error: "Impossible de vérifier l’accès. Réessayez."},
    nl: {title: "Doorgaan met Google", intro: "Log in om BOTIA te gebruiken.", checking: "Toegang controleren…", denied: "Je hebt je leeslimiet bereikt.", error: "De toegang kon niet worden gecontroleerd. Probeer het opnieuw."},
    it: {title: "Continua con Google", intro: "Accedi per usare BOTIA.", checking: "Verifica dell’accesso…", denied: "Hai raggiunto il limite di letture.", error: "Impossibile verificare l’accesso. Riprova."},
    pt: {title: "Continuar com o Google", intro: "Inicia sessão para usar o BOTIA.", checking: "A verificar o acesso…", denied: "Atingiste o teu limite de leituras.", error: "Não foi possível verificar o acesso. Tenta novamente."},
    pl: {title: "Kontynuuj z Google", intro: "Zaloguj się, aby korzystać z BOTIA.", checking: "Sprawdzanie dostępu…", denied: "Osiągnięto limit odczytów.", error: "Nie udało się sprawdzić dostępu. Spróbuj ponownie."},
    ro: {title: "Continuă cu Google", intro: "Conectează-te pentru a folosi BOTIA.", checking: "Se verifică accesul…", denied: "Ai atins limita de citiri.", error: "Accesul nu a putut fi verificat. Încearcă din nou."},
    ru: {title: "Продолжить с Google", intro: "Войдите, чтобы пользоваться BOTIA.", checking: "Проверка доступа…", denied: "Лимит прочтений исчерпан.", error: "Не удалось проверить доступ. Попробуйте ещё раз."},
    tr: {title: "Google ile devam et", intro: "BOTIA’yı kullanmak için oturum açın.", checking: "Erişim kontrol ediliyor…", denied: "Okuma sınırınıza ulaştınız.", error: "Erişim doğrulanamadı. Tekrar deneyin."},
    zh: {title: "使用 Google 继续", intro: "登录后即可使用 BOTIA。", checking: "正在检查访问权限…", denied: "您已达到读取次数上限。", error: "无法验证访问权限，请重试。"},
    id: {title: "Lanjutkan dengan Google", intro: "Masuk untuk menggunakan BOTIA.", checking: "Memeriksa akses…", denied: "Anda telah mencapai batas pembacaan.", error: "Akses tidak dapat diperiksa. Coba lagi."},
    ko: {title: "Google 계정으로 계속", intro: "BOTIA를 이용하려면 로그인하세요.", checking: "이용 가능 여부를 확인하는 중…", denied: "읽기 한도에 도달했습니다.", error: "이용 권한을 확인할 수 없습니다. 다시 시도하세요."}
  };

  function text() {
    return TEXTS[lang()] || TEXTS.en;
  }

  function setStatus(message, error = false) {
    const node = document.getElementById("botia-auth-status");
    if (!node) return;

    node.textContent = message || "";
    node.style.color = error ? "#d97070" : "#c0a08c";
  }

  function showLogin() {
    const panel = document.getElementById("botia-auth-panel");
    const box = document.querySelector(".try-box");

    if (panel) {
      panel.hidden = false;
      // Restore the login content if it was replaced
      const copy = text();
      panel.innerHTML = `
        <div style="color:#ffd8bd;font-size:1.05rem;font-weight:700;margin-bottom:8px">
          ${copy.title}
        </div>
        <div style="color:#9c8578;font-size:.88rem;margin-bottom:16px">
          ${copy.intro}
        </div>
        <div id="botia-google-button" style="display:flex;justify-content:center"></div>
        <div id="botia-auth-status"
             style="font-size:.86rem;margin-top:12px;min-height:1.3em"></div>
      `;
      // Re-render Google button
      renderGoogleButton();
    }
    if (box) box.hidden = true;
  }

  function showLimitReached() {
    const panel = document.getElementById("botia-auth-panel");
    const box = document.querySelector(".try-box");

    if (panel) {
      panel.hidden = false;
      const copy = text();
      panel.innerHTML = `
        <div style="color:#ffd8bd;font-size:1.05rem;font-weight:700;margin-bottom:8px">
          ${copy.denied}
        </div>
        <div id="botia-auth-status"
             style="font-size:.86rem;margin-top:12px;min-height:1.3em;color:#d97070"></div>
      `;
    }
    if (box) box.hidden = true;
  }

  function showTry() {
    const panel = document.getElementById("botia-auth-panel");
    const box = document.querySelector(".try-box");

    if (panel) panel.hidden = true;
    if (box) box.hidden = false;
  }

  function clearSession() {
    googleToken = "";
    uid = "";

    try {
      sessionStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(UID_KEY);
    } catch (_) {}
  }

  async function checkAccess() {
    if (!googleToken) {
      showLogin();
      return { allowed: false, uid: "" };
    }

    setStatus(text().checking);

    const form = new FormData();
    form.append("google_id_token", googleToken);
    form.append("lang", lang());
    form.append("zona", "");

    if (uid) {
      form.append("uid", uid);
    }

    try {
      const response = await fetch(ACCESS_ENDPOINT, {
        method: "POST",
        body: form
      });

      let data = {};

      try {
        data = await response.json();
      } catch (_) {}

      if (
        response.status === 401 ||
        data.error === "GOOGLE_AUTH_REQUIRED" ||
        data.error === "INVALID_GOOGLE_TOKEN" ||
        data.error === "INVALID_GOOGLE_IDENTITY"
      ) {
        clearSession();
        showLogin();
        setStatus(text().error, true);
        return { allowed: false, uid: "" };
      }

      if (!response.ok || data.error) {
        setStatus(text().error, true);
        return { allowed: false, uid: uid };
      }

      uid = data.uid || uid;

      try {
        sessionStorage.setItem(TOKEN_KEY, googleToken);
        sessionStorage.setItem(UID_KEY, uid);
      } catch (_) {}

      if (data.allowed !== true) {
        // If the user has reached the free limit, redirect to subscription page
        if (data.reason === "free_limit_reached" || (data.es_premium === false && Number(data.contador_fotos || 0) >= 5)) {
          window.location.href =
            BotiaRoutes.href("/subscription.html");
          return {
            allowed: false,
            uid: uid,
            reason: data.reason
          };
        }

        // For other denial reasons (e.g., monthly limit for premium users)
        showLimitReached();
        return {
          allowed: false,
          uid: uid,
          reason: data.reason || ""
        };
      }

      setStatus("");
      showTry();

      return {
        allowed: true,
        uid: uid,
        reason: data.reason || ""
      };
    } catch (error) {
      console.error("BOTIA access check failed", error);
      setStatus(text().error, true);

      return {
        allowed: false,
        uid: uid
      };
    }
  }

  async function handleGoogleCredential(response) {
    googleToken = response && response.credential
      ? response.credential
      : "";

    if (!googleToken) {
      setStatus(text().error, true);
      return;
    }

    await checkAccess();
  }

  function renderGoogleButton() {
    if (!window.google || !google.accounts || !google.accounts.id) {
      return;
    }

    google.accounts.id.initialize({
      client_id: GOOGLE_CLIENT_ID,
      callback: handleGoogleCredential
    });

    google.accounts.id.renderButton(
      document.getElementById("botia-google-button"),
      {
        type: "standard",
        theme: "outline",
        size: "large",
        shape: "pill",
        text: "continue_with",
        locale: lang(),
        width: 280
      }
    );
  }

  function loadGoogle() {
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = renderGoogleButton;
    script.onerror = () => setStatus(text().error, true);
    document.head.appendChild(script);
  }

  function buildPanel() {
    const box = document.querySelector(".try-box");
    if (!box) return;

    const copy = text();

    const panel = document.createElement("section");
    panel.id = "botia-auth-panel";
    panel.style.cssText =
      "background:rgba(24,13,13,.92);" +
      "border:1px solid rgba(190,122,72,.35);" +
      "border-radius:14px;" +
      "padding:22px 20px;" +
      "margin:0 0 24px;" +
      "text-align:center;";

    panel.innerHTML = `
      <div style="color:#ffd8bd;font-size:1.05rem;font-weight:700;margin-bottom:8px">
        ${copy.title}
      </div>
      <div style="color:#9c8578;font-size:.88rem;margin-bottom:16px">
        ${copy.intro}
      </div>
      <div id="botia-google-button" style="display:flex;justify-content:center"></div>
      <div id="botia-auth-status"
           style="font-size:.86rem;margin-top:12px;min-height:1.3em"></div>
    `;

    box.before(panel);
    box.hidden = true;
  }

  async function init() {
    buildPanel();

    try {
      googleToken = sessionStorage.getItem(TOKEN_KEY) || "";
      uid = sessionStorage.getItem(UID_KEY) || "";
    } catch (_) {}

    loadGoogle();

    if (googleToken) {
      await checkAccess();
    } else {
      showLogin();
    }
  }

  window.BOTIA_WEB_AUTH = {
    ensureAccess: checkAccess,
    getUid: () => uid
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
