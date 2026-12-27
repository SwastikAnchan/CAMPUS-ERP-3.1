import api from './api';

export const getCaptcha = async () => {
  const response = await api.get('/auth/captcha');
  return response.data;
};

export const login = async (identifier, password, captcha_id, captcha_solution, otp,portal='student') => {
  const response = await api.post(portal==='student'?'/auth/login':'/auth/portal/'+portal+'/login', {
    identifier,
    username: identifier, otp,
    password,
    captcha_id,
    captcha_solution,
  });
  if (response.data.access_token) {
    localStorage.setItem('token', response.data.access_token);
    localStorage.removeItem('user');
  }
  return response.data;
};

export const getCurrentUser = async () => {
  const response = await api.get('/auth/me');
  return response.data;
};

export const logout = () => {
  const revoke=api.delete('/services/sessions/current').catch(()=>{});
  localStorage.removeItem('token');
  localStorage.removeItem('user');
  return revoke;
};

export const forgotPassword = async ({ channel, destination, captcha_id, captcha_solution }) => {
  const response = await api.post('/auth/forgot-password', {
    channel,
    destination,
    captcha_id,
    captcha_solution,
  });
  return response.data;
};

export const verifyResetCode = async ({ destination, code }) => {
  const response = await api.post('/auth/verify-code', {
    destination,
    code,
  });
  return response.data;
};

export const resetPassword = async ({ destination, code, new_password }) => {
  const response = await api.post('/auth/reset-password', {
    destination,
    code,
    new_password,
  });
  return response.data;
};

export const changePassword = async ({ current_password, new_password }) => {
  const response = await api.post('/auth/change-password', {
    current_password,
    new_password,
  });
  return response.data;
};
