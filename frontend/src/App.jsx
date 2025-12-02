import React from "react";
import { Routes, Route } from "react-router-dom";
import { ThemeProvider } from "@mui/material/styles";
import CssBaseline from "@mui/material/CssBaseline";
import Navbar from "./components/layout/Navbar";
import theme from "./assets/styles/theme";
import { appRoutes } from "./config/routes";
import { AuthProvider } from "./context/AuthContext";

function App() {
  console.log("API Host:", process.env.REACT_APP_API_HOST);
  console.log("API Port:", process.env.REACT_APP_API_PORT);
  return (
    <AuthProvider>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            minHeight: "100vh",
          }}
        >
          <Navbar />
          <main
            style={{
              flex: 1,
              marginTop: "60px",
              padding: "24px",
              backgroundColor: "#f5f5f5",
            }}
          >
            <Routes>
              {appRoutes.map((route) => (
                <Route
                  key={route.path}
                  path={route.path}
                  element={route.element}
                />
              ))}
            </Routes>
          </main>
        </div>
      </ThemeProvider>
    </AuthProvider>
  );
}

export default App;
