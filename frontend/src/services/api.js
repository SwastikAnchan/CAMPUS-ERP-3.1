import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

const apiConfig = {
  withCredentials: true,
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
};

const api = axios.create(apiConfig);
export const applicationApi = axios.create({
  ...apiConfig,
  headers: { ...apiConfig.headers, 'X-Campus-Request': 'browser' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  config.headers['X-Campus-Request']='browser';
  config.sessionMarker=token;
  if (token && !token.startsWith('cookie-')) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let renewing;
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const cfg=error.config
    if(error.response?.status===401&&cfg?.sessionMarker?.startsWith('cookie-')&&cfg.sessionMarker===localStorage.getItem('token')&&!cfg.retried&&!cfg.url.endsWith('/login')){
      cfg.retried=true
      try{
        renewing??=axios.post(API_BASE_URL+'/auth/refresh',{}, {withCredentials:true,headers:{'X-Campus-Request':'browser'}}).finally(()=>{renewing=null})
        await renewing
        if(cfg.sessionMarker===localStorage.getItem('token')) return api(cfg)
      }catch{}
    }
    if (error.response?.status === 401 && error.config?.sessionMarker && error.config.sessionMarker === localStorage.getItem('token')) {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      window.dispatchEvent(new Event('auth:unauthorized'));
    }
    return Promise.reject(error);
  }
);

export const getHealthCheck = async () => {
  const response = await api.get('/health');
  return response.data;
};

export const errorMessage = (error, fallback) => {
  const detail = error.response?.data?.detail;
  if (Array.isArray(detail)) return detail.map(item => item.msg).join('. ');
  return typeof detail === 'string' ? detail : fallback;
};

export default api;


export async function downloadFile(path, filename, params) {
  const response = await api.get(path, { params, responseType: 'blob' });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
