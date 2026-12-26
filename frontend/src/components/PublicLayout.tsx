import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../lib/auth";
import Footer from "./Footer";
import { Wordmark } from "./Logo";

/** Header and footer for pages that work without an account. */
export default function PublicLayout({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return (
    <div className="public">
      <header className="public-top">
        <Link to="/" className="home-link" aria-label="NutriSnap home"><Wordmark /></Link>
        <nav aria-label="Account" className="btn-row">
          {user ? <Link className="btn btn-sm" to="/">Open the app</Link> : <>
            <Link className="btn btn-ghost btn-sm" to="/login">Sign in</Link>
            <Link className="btn btn-sm" to="/register">Sign up</Link>
          </>}
        </nav>
      </header>
      <main id="main">{children}</main>
      <Footer />
    </div>
  );
}
