import { createContext, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "../lib/api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function boot() {
      if (getToken()) {
        try {
          const me = await api.me();
          setUser(me);
        } catch (e) {
          setToken(null);
        }
      }
      setLoading(false);
    }
    boot();
  }, []);

  function login(token, userObj) {
    setToken(token);
    setUser(userObj);
  }
  function logout() {
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
