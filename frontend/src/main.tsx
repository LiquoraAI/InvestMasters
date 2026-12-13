import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles/app.css";

const liquoraLogo = new URL("./liquora-logo-light.png", import.meta.url).href;

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <nav className="go-app-nav" aria-label="应用导航">
      <a className="go-app-brand" href="/" aria-label="Liquora 首页">
        <img src={liquoraLogo} alt="Liquora AI" width={96} height={26} />
      </a>
      <a href="/" aria-current="page">投资大师</a>
      <a href="/yt/">YouTube 笔记</a>
      <a href="/tp/">TP Financial</a>
    </nav>
    <App />
  </React.StrictMode>
);
