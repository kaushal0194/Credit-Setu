const rawBase = import.meta.env.VITE_API_BASE_URL;

export const API_BASE =
  rawBase !== undefined
    ? rawBase.replace(/\/$/, '')
    : import.meta.env.PROD
      ? ''
      : 'http://localhost:8000';
