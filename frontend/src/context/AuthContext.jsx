import { errorMessage } from '../services/api';
import React, { createContext, useContext, useState, useEffect } from 'react';
import { login as apiLogin, logout as apiLogout, getCurrentUser } from '../services/authService';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [initializing, setInitializing] = useState(Boolean(localStorage.getItem("token")));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    const handleUnauthorized = () => {
      setUser(null);
    };

    window.addEventListener('auth:unauthorized', handleUnauthorized);

    const token = localStorage.getItem('token');
    if (token) {
      getCurrentUser()
        .then((userData) => {
          if (localStorage.getItem('token') === token) setUser(userData);
        })
        .catch((err) => {
          if (localStorage.getItem("token") !== token) return;
          if ([401, 403].includes(err.response?.status)) {
            localStorage.removeItem("token");
            localStorage.removeItem("user");
          } else {
            setError("Could not reach the server. Refresh to retry your session.");
          }
        }).finally(() => setInitializing(false));
    } else {
      // If no token exists, ensure user is not stuck in state
      localStorage.removeItem('user');
      setUser(null);
    }

    return () => {
      window.removeEventListener('auth:unauthorized', handleUnauthorized);
    };
  }, []);


  const login = async (identifier, password, captcha_id, captcha_solution, otp,portal) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiLogin(identifier, password, captcha_id, captcha_solution, otp,portal);
      setUser(data);
      return data;
    } catch (err) {
      const msg = errorMessage(err, 'Sign-in failed. Try again.');
      setError(msg);
      throw new Error(msg);
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    const task=apiLogout();
    setUser(null);return task;
  };

  return (
    <AuthContext.Provider value={{ user, login, logout, initializing, loading, error, setError }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
