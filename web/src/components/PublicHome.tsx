import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { ThemeSwitcher } from "@/components/ThemeSwitcher";

export function PublicHome() {
  return (
    <main className="public-home">
      <header className="public-home-nav">
        <Link href="/home" className="public-home-brand" aria-label="SAARTHI home">
          <BrandMark className="public-home-brand-mark" width={54} height={42} />
          <span>SAARTHI</span>
        </Link>

        <nav className="public-home-nav-links" aria-label="Main navigation">
          <Link href="#how-it-works">How it works</Link>
          <Link href="#capabilities">What SAARTHI does</Link>
          <Link href="/metrics">Metrics</Link>
          <ThemeSwitcher />
          <Link href="/login" className="public-signin-link">
            <SignInIcon />
            <span>Sign in</span>
          </Link>
        </nav>
      </header>

      <section className="public-hero" aria-labelledby="public-title">
        <div className="public-hero-copy">
          <p className="app-eyebrow">VOICE · VISION · GUIDANCE</p>
          <h1 id="public-title">
            Field work, <em>made clearer.</em>
          </h1>
          <p className="public-hero-description">
            Meet SAARTHI, your step-by-step guide for field tasks. Bring your own checklist and get clear guidance as you work.
          </p>
          <div className="public-hero-actions">
            <Link href="/workspace" className="public-primary-action">
              Open workspace
              <ArrowIcon />
            </Link>
            <Link href="#how-it-works" className="public-secondary-action">
              Explore how it works
            </Link>
          </div>
          <div className="public-proof-row" aria-label="SAARTHI features">
            <span>Guided steps</span>
            <span>Voice support</span>
            <span>Photo evidence</span>
          </div>
        </div>

        <div className="public-hero-art">
          <BrandMark className="public-hero-logo" width={620} height={466} />
          <div className="public-art-caption">
            <span className="public-art-status" aria-hidden="true" />
            <div>
              <p>YOUR FIELDWORK COMPANION</p>
              <span>One clear next step at a time</span>
            </div>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="public-how" aria-labelledby="how-title">
        <div className="public-section-heading">
          <p className="app-eyebrow">A PRACTICAL WAY TO GET THINGS DONE</p>
          <h2 id="how-title">From your task list to work completed.</h2>
        </div>
        <div id="capabilities" className="public-feature-grid">
          <article className="public-feature-card">
            <span className="public-feature-number">01</span>
            <h3>Bring your checklist</h3>
            <p>Upload your own task list and SAARTHI organizes it into a clear sequence.</p>
          </article>
          <article className="public-feature-card">
            <span className="public-feature-number">02</span>
            <h3>Follow one step at a time</h3>
            <p>Get the next instruction in the chat, with voice guidance when you want it.</p>
          </article>
          <article className="public-feature-card">
            <span className="public-feature-number">03</span>
            <h3>Capture what matters</h3>
            <p>Record observations and add photos when a step asks for evidence.</p>
          </article>
        </div>
      </section>

      <footer className="public-home-footer">
        <div className="public-home-footer-brand">
          <BrandMark className="public-home-footer-mark" width={38} height={30} />
          <span>SAARTHI</span>
        </div>
        <span>VOICE · VISION · GUIDANCE</span>
        <Link href="/workspace">Enter the workspace <ArrowIcon /></Link>
      </footer>
    </main>
  );
}

function SignInIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M15 20v-1.7c0-2-1.8-3.6-4-3.6H7c-2.2 0-4 1.6-4 3.6V20M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM16 11h5m-2.5-2.5L21 11l-2.5 2.5" />
    </svg>
  );
}

function ArrowIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M4 12h15m-6-6 6 6-6 6" />
    </svg>
  );
}
