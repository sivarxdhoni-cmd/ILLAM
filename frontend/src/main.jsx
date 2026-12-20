import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import "./features/resource-discovery/resource-discovery.css";
import "./features/customer-project/customer-project.css";
import "./styles/app.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
