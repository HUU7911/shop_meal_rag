
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { errorMessage } from '../lib/format'

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID
const GOOGLE_REDIRECT_URI = import.meta.env.VITE_GOOGLE_REDIRECT_URI

function startGoogleLogin() {
  const params = new URLSearchParams({
    client_id: GOOGLE_CLIENT_ID ?? '',
    redirect_uri: GOOGLE_REDIRECT_URI ?? '',
    response_type: 'code',
    scope: 'openid email profile',
    prompt: 'select_account',
  })

  window.location.href = `https://accounts.google.com/o/oauth2/v2/auth?${params}`
}

interface LocationState {
  from?: string
  registered?: string
}

const styles = `
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

  .ai-login {
    min-height: 100vh;
    min-height: 100svh;
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 65px 24px 45px;
    background: #080a25;
    color: #fff;
    font-family: 'Inter', sans-serif;
    isolation: isolate;
  }

  .ai-login *,
  .ai-login *::before,
  .ai-login *::after {
    box-sizing: border-box;
  }

  .ai-login-bg {
    position: absolute;
    inset: 0;
    z-index: -3;
    background:
      radial-gradient(ellipse at 20% 48%, rgba(116, 14, 151, .42), transparent 48%),
      radial-gradient(ellipse at 76% 55%, rgba(51, 37, 141, .19), transparent 45%),
      linear-gradient(120deg, #090b2a 0%, #0b0b2b 50%, #080a24 100%);
  }

  .ai-login-glow {
    position: absolute;
    z-index: -2;
    width: 650px;
    height: 650px;
    border-radius: 50%;
    filter: blur(130px);
    pointer-events: none;
  }

  .ai-login-glow.left {
    left: -350px;
    top: 10%;
    background: rgba(151, 26, 189, .23);
  }

  .ai-login-glow.right {
    right: -400px;
    bottom: -20%;
    background: rgba(82, 53, 206, .17);
  }

  .ai-login-orbit {
    position: absolute;
    z-index: -1;
    width: 780px;
    height: 780px;
    right: -330px;
    top: 50%;
    transform: translateY(-50%);
    border: 1px solid rgba(156, 151, 226, .15);
    border-radius: 50%;
    pointer-events: none;
  }

  .ai-login-orbit::before,
  .ai-login-orbit::after {
    content: '';
    position: absolute;
    inset: 120px;
    border: 1px solid rgba(156, 151, 226, .12);
    border-radius: 50%;
  }

  .ai-login-orbit::after {
    inset: 230px;
    border-color: rgba(156, 151, 226, .09);
  }

  .ai-login-star {
    position: absolute;
    z-index: -1;
    color: white;
    font-size: 65px;
    top: 7%;
    right: 17%;
    filter: drop-shadow(0 0 20px rgba(191, 171, 255, .8));
    animation: ai-star 4s ease-in-out infinite;
    pointer-events: none;
  }

  @keyframes ai-star {
    0%, 100% { transform: rotate(0deg) scale(1); }
    50% { transform: rotate(18deg) scale(1.12); }
  }

  /* Brand logo */

  .ai-login-header {
    position: absolute;
    top: 25px;
    left: 45px;
    z-index: 5;
    display: flex;
    align-items: center;
    gap: 11px;
    color: #fff;
    font-size: 20px;
    font-weight: 750;
    letter-spacing: -.8px;
    text-decoration: none;
    transition: opacity .2s ease;
  }

  .ai-login-header:hover {
    opacity: .85;
  }

  .ai-login-header img {
    display: block;
    width: 42px;
    height: 42px;
    object-fit: contain;
    flex-shrink: 0;
  }

  .ai-login-header span {
    color: #b58aff;
  }

  /* Main content */

  .ai-login-content {
    width: 100%;
    max-width: 1120px;
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    z-index: 2;
  }

  .ai-login-heading {
    text-align: center;
    margin-bottom: 45px;
  }

  .ai-login-heading h1 {
    margin: 0;
    font-size: clamp(36px, 5.2vw, 66px);
    font-weight: 500;
    letter-spacing: -3.5px;
    line-height: 1.2;
    color: #fff;
  }

  .ai-login-heading p {
    margin: 25px 0 0;
    color: #aaa8c3;
    font-size: 15px;
    line-height: 1.9;
    font-weight: 400;
  }

  /* Login form */

  .ai-login-form {
    width: 100%;
    max-width: 448px;
    position: relative;
    z-index: 3;
  }

  .ai-login-social {
    display: flex;
    gap: 12px;
    margin-bottom: 24px;
  }

  .ai-google-button {
    width: 100%;
    height: 49px;
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 12px;
    border: 1px solid rgba(183, 172, 222, .2);
    border-radius: 30px;
    background: rgba(255, 255, 255, .025);
    color: #e2dfee;
    font-family: inherit;
    font-size: 13px;
    cursor: pointer;
    transition: all .25s ease;
  }

  .ai-google-button:hover {
    border-color: rgba(174, 128, 255, .75);
    background: rgba(153, 91, 255, .12);
    transform: translateY(-2px);
  }

  .ai-google-button svg {
    width: 19px;
    height: 19px;
    flex-shrink: 0;
  }

  .ai-login-divider {
    display: flex;
    align-items: center;
    gap: 15px;
    margin: 24px 0;
    color: #9693b1;
    font-size: 12px;
  }

  .ai-login-divider::before,
  .ai-login-divider::after {
    content: '';
    flex: 1;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(172, 157, 220, .22));
  }

  .ai-login-divider::after {
    transform: rotate(180deg);
  }

  .ai-login-field {
    margin-bottom: 23px;
  }

  .ai-login-field label {
    display: block;
    margin-bottom: 10px;
    color: #f0edf9;
    font-size: 13px;
    font-weight: 500;
  }

  .ai-login-input {
    width: 100%;
    height: 49px;
    padding: 0 14px;
    outline: none;
    border: 1px solid rgba(165, 165, 198, .1);
    border-radius: 9px;
    background: rgba(100, 105, 130, .43);
    color: #fff;
    font-family: inherit;
    font-size: 13px;
    transition: all .2s ease;
  }

  .ai-login-input::placeholder {
    color: rgba(209, 207, 228, .45);
  }

  .ai-login-input:focus {
    border-color: #ae70f7;
    background: rgba(108, 99, 145, .42);
    box-shadow: 0 0 0 3px rgba(160, 91, 246, .13);
  }

  .ai-login-password {
    position: relative;
  }

  .ai-login-password .ai-login-input {
    padding-right: 55px;
  }

  .ai-password-toggle {
    position: absolute;
    right: 13px;
    top: 50%;
    transform: translateY(-50%);
    padding: 5px;
    border: none;
    background: none;
    color: #aaa7c5;
    font-family: inherit;
    font-size: 11px;
    cursor: pointer;
  }

  .ai-password-toggle:hover {
    color: #d0a3ff;
  }

  /* Notifications */

  .ai-login-error,
  .ai-login-success {
    padding: 12px 14px;
    margin-bottom: 20px;
    border-radius: 9px;
    font-size: 12px;
    line-height: 1.6;
  }

  .ai-login-error {
    color: #ffaaaa;
    background: rgba(255, 70, 100, .1);
    border: 1px solid rgba(255, 70, 100, .2);
  }

  .ai-login-success {
    color: #9cf1bd;
    background: rgba(55, 210, 125, .09);
    border: 1px solid rgba(55, 210, 125, .2);
  }

  /* Submit button */

  .ai-login-submit {
    width: 100%;
    height: 56px;
    margin-top: 4px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 13px;
    border: none;
    border-radius: 40px;
    background: linear-gradient(100deg, #a65be7 0%, #b16ce9 50%, #9656e8 100%);
    color: #140d28;
    font-family: inherit;
    font-size: 13px;
    font-weight: 750;
    cursor: pointer;
    box-shadow: 0 8px 35px rgba(159, 83, 227, .2);
    transition: all .25s ease;
  }

  .ai-login-submit:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 10px 40px rgba(169, 91, 241, .4);
    filter: brightness(1.1);
  }

  .ai-login-submit:disabled {
    opacity: .6;
    cursor: not-allowed;
  }

  .ai-login-submit span {
    font-size: 21px;
    font-weight: 400;
  }

  /* Register link */

  .ai-login-register {
    margin-top: 21px;
    color: #e0ddeb;
    font-size: 12px;
  }

  .ai-login-register a {
    color: #8fbbfa;
    text-decoration: none;
    font-weight: 600;
    transition: color .2s;
  }

  .ai-login-register a:hover {
    color: #c6a1ff;
  }

  .ai-login-footer {
    position: absolute;
    bottom: 20px;
    color: rgba(164, 160, 194, .48);
    font-size: 10px;
    letter-spacing: .5px;
    text-align: center;
    padding: 0 15px;
  }

  /* Decorative robot */

  .ai-robot {
    position: absolute;
    left: max(calc((100vw - 1120px) / 2 - 80px), 4%);
    top: 50%;
    transform: translateY(-35%);
    z-index: 1;
    font-size: clamp(90px, 12vw, 160px);
    filter: drop-shadow(0 10px 35px rgba(189, 122, 255, .35));
    animation: ai-float 5s ease-in-out infinite;
    user-select: none;
    pointer-events: none;
  }

  @keyframes ai-float {
    0%, 100% { transform: translateY(-35%); }
    50% { transform: translateY(-42%); }
  }

  /* Decorative planet */

  .ai-planet {
    position: absolute;
    right: max(calc((100vw - 1120px) / 2 - 80px), 4%);
    top: 50%;
    transform: translateY(-35%);
    width: clamp(100px, 15vw, 190px);
    height: clamp(100px, 15vw, 190px);
    border-radius: 50%;
    background:
      radial-gradient(ellipse at 35% 30%, #e4b7ff 0%, #a95ce9 18%, #6730b9 48%, #261052 78%);
    box-shadow:
      inset -15px -20px 35px rgba(9, 5, 38, .75),
      inset 10px 10px 25px rgba(255, 255, 255, .24),
      0 0 65px rgba(155, 83, 255, .28);
    animation: ai-planet-float 6s ease-in-out infinite;
    pointer-events: none;
  }

  .ai-planet::before {
    content: '';
    position: absolute;
    width: 155%;
    height: 43%;
    top: 29%;
    left: -27%;
    border: clamp(7px, 1vw, 12px) solid #a76cda;
    border-left-color: #d0a1ff;
    border-right-color: #7540bc;
    border-radius: 50%;
    transform: rotate(20deg);
    box-shadow: 0 0 15px rgba(186, 130, 255, .4);
  }

  .ai-planet::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: 50%;
    background: linear-gradient(140deg, transparent 40%, rgba(8, 6, 38, .45));
  }

  @keyframes ai-planet-float {
    0%, 100% { transform: translateY(-35%) rotate(-5deg); }
    50% { transform: translateY(-42%) rotate(5deg); }
  }

  /* Tablet */

  @media (max-width: 1050px) {
    .ai-robot {
      left: 2%;
      font-size: 90px;
      opacity: .45;
    }

    .ai-planet {
      right: 2%;
      width: 110px;
      height: 110px;
      opacity: .55;
    }
  }

  /* Mobile */

  @media (max-width: 700px) {
    .ai-login {
      padding: 95px 22px 65px;
    }

    .ai-login-header {
      left: 22px;
      top: 22px;
      font-size: 17px;
      gap: 9px;
    }

    .ai-login-header img {
      width: 34px;
      height: 34px;
    }

    .ai-login-heading {
      margin-bottom: 32px;
    }

    .ai-login-heading h1 {
      font-size: clamp(32px, 8vw, 43px);
      letter-spacing: -1.8px;
    }

    .ai-login-heading p {
      margin-top: 15px;
      font-size: 12px;
    }

    .ai-login-heading p br {
      display: none;
    }

    .ai-robot {
      left: -20px;
      top: 18%;
      font-size: 65px;
      opacity: .2;
    }

    .ai-planet {
      right: -35px;
      top: 80%;
      width: 100px;
      height: 100px;
      opacity: .3;
    }

    .ai-login-orbit {
      right: -500px;
    }

    .ai-login-footer {
      bottom: 17px;
      font-size: 9px;
    }
  }

  @media (max-width: 380px) {
    .ai-login {
      padding-left: 17px;
      padding-right: 17px;
    }

    .ai-login-heading h1 {
      font-size: 30px;
    }

    .ai-login-social {
      flex-direction: column;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ai-login *,
    .ai-login *::before,
    .ai-login *::after {
      animation: none !important;
      transition: none !important;
    }
  }
`

export function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const state = useLocation().state as LocationState | null

  const [username, setUsername] = useState(state?.registered ?? '')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [showPassword, setShowPassword] = useState(false)

  if (user) {
    return <Navigate to={state?.from ?? '/chat'} replace />
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)

    try {
      await login(username.trim(), password)
      navigate(state?.from ?? '/chat', { replace: true })
    } catch (err) {
      setError(errorMessage(err, {
        1005: 'Tên đăng nhập hoặc mật khẩu không đúng.',
      }))
    } finally {
      setBusy(false)
    }
  }

  return (
      <>
        <style>{styles}</style>

        <main className="ai-login">
          <div className="ai-login-bg" />
          <div className="ai-login-glow left" />
          <div className="ai-login-glow right" />
          <div className="ai-login-orbit" />
          <div className="ai-login-star" aria-hidden="true">✦</div>

          <Link to="/chat" className="ai-login-header">
            <img
                src="/chatboticon.png"
                alt="huumodAI Logo"
                width={42}
                height={42}
            />
            <div>
              huumod<span>AI</span>
            </div>
          </Link>

          <div className="ai-robot" aria-hidden="true">🤖</div>
          <div className="ai-planet" aria-hidden="true" />

          <section className="ai-login-content">
            <div className="ai-login-heading">
              <h1>Sign in to your account</h1>
              <p>
                huumodAI is powered by advanced artificial intelligence
                <br />
                and designed to make every interaction meaningful.
              </p>
            </div>

            <div className="ai-login-form">
              {state?.registered && (
                  <div className="ai-login-success">
                    Tài khoản đã được tạo thành công. Hãy đăng nhập để tiếp tục.
                  </div>
              )}

              {error && (
                  <div className="ai-login-error" role="alert">
                    {error}
                  </div>
              )}

              {GOOGLE_CLIENT_ID && GOOGLE_REDIRECT_URI && (
                  <>
                    <div className="ai-login-social">
                      <button
                          className="ai-google-button"
                          type="button"
                          onClick={startGoogleLogin}
                      >
                        <svg viewBox="0 0 48 48" aria-hidden="true">
                          <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.5l6.7-6.7C35.6 2.5 30.3 0 24 0 14.6 0 6.5 5.4 2.5 13.3l7.8 6.1C12.2 13.6 17.6 9.5 24 9.5Z"/>
                          <path fill="#4285F4" d="M46 24.5c0-1.6-.2-3.2-.5-4.7H24v9h12.4c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8C43.4 37.8 46 31.7 46 24.5Z"/>
                          <path fill="#FBBC05" d="M10.3 28.6a14.5 14.5 0 0 1 0-9.2l-7.8-6.1a24 24 0 0 0 0 21.4l7.8-6.1Z"/>
                          <path fill="#34A853" d="M24 48c6.5 0 12-2.1 16-5.7l-7.5-5.8c-2.1 1.4-4.8 2.2-8.5 2.2-6.4 0-11.8-4.1-13.7-9.8l-7.8 6.1C6.5 43.1 14.6 48 24 48Z"/>
                        </svg>
                        Tiếp tục với Google
                      </button>
                    </div>

                    <div className="ai-login-divider">Or</div>
                  </>
              )}

              <form onSubmit={submit}>
                <div className="ai-login-field">
                  <label htmlFor="login-username">Username</label>
                  <input
                      id="login-username"
                      className="ai-login-input"
                      type="text"
                      placeholder="Enter your username"
                      autoComplete="username"
                      autoFocus={!state?.registered}
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                  />
                </div>

                <div className="ai-login-field">
                  <label htmlFor="login-password">Password</label>
                  <div className="ai-login-password">
                    <input
                        id="login-password"
                        className="ai-login-input"
                        type={showPassword ? 'text' : 'password'}
                        placeholder="Enter your password"
                        autoComplete="current-password"
                        autoFocus={!!state?.registered}
                        required
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                    />

                    <button
                        className="ai-password-toggle"
                        type="button"
                        onClick={() => setShowPassword(!showPassword)}
                        aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? 'Hide' : 'Show'}
                    </button>
                  </div>
                </div>

                <button
                    className="ai-login-submit"
                    type="submit"
                    disabled={busy}
                >
                  {busy ? 'SIGNING IN...' : 'LOGIN NOW'}
                  {!busy && <span>↗</span>}
                </button>
              </form>

              <p className="ai-login-register">
                Don't have an account?{' '}
                <Link to="/register">Sign up</Link>
              </p>
            </div>
          </section>

          <footer className="ai-login-footer">
            © 2026 huumodAI · Intelligent conversations, limitless possibilities.
          </footer>
        </main>
      </>
  )
}
