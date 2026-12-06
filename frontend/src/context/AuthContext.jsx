import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  // undefined = still checking, null = signed out, object = signed in
  const [user, setUser] = useState(undefined);
  const [serverDown, setServerDown] = useState(false); // no answer at all (not "signed out")

  const checkAuth = useCallback(async () => {
    try {
      const { data } = await api.get("/auth/me");
      setUser(data);
      setServerDown(false);
    } catch (e) {
      if (!e?.response) {
        setServerDown(true); // keep the user as unknown: they are not signed out, the server is unreachable
        return;
      }
      setServerDown(false);
      setUser(null);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const tryDemo = async () => {
    const { data } = await api.post("/auth/demo");
    setUser(data);
    return data;
  };

  const login = async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    setUser(data);
    return data;
  };

  const register = async (email, password, name) => {
    const { data } = await api.post("/auth/register", { email, password, name });
    // a language picked before signing up (on the landing page) becomes the account's, for every browser
    const lang = localStorage.getItem("bridge.lang");
    if (lang === "en" || lang === "zh") await api.put("/profile/language", { ui_language: lang }).catch(() => {});
    setUser(data);
    return data;
  };

  const logout = async () => {
    try {
      await api.post("/auth/logout");
    } finally {
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={{ user, serverDown, checkAuth, tryDemo, login, register, logout }}>{children}</AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
