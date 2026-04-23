import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import App from "./App";
import Landing from "./routes/Landing";
import Game from "./routes/Game";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/game/:id" element={<Game />} />
        </Routes>
      </App>
    </BrowserRouter>
  </React.StrictMode>,
);
