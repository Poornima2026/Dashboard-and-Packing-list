/**
 * Cache Clearing Utility for Frontend
 * Clears localStorage, sessionStorage, and browser cache
 */

/**
 * Clear all localStorage data
 */
export const clearLocalStorage = () => {
  try {
    localStorage.clear();
    console.log('✅ localStorage cleared');
    return true;
  } catch (error) {
    console.error('❌ Error clearing localStorage:', error);
    return false;
  }
};

/**
 * Clear all sessionStorage data
 */
export const clearSessionStorage = () => {
  try {
    sessionStorage.clear();
    console.log('✅ sessionStorage cleared');
    return true;
  } catch (error) {
    console.error('❌ Error clearing sessionStorage:', error);
    return false;
  }
};

/**
 * Clear specific localStorage items (keep user login)
 */
export const clearCacheKeepLogin = () => {
  try {
    const user = localStorage.getItem('user');
    const token = localStorage.getItem('token');
    
    localStorage.clear();
    
    if (user) localStorage.setItem('user', user);
    if (token) localStorage.setItem('token', token);
    
    console.log('✅ Cache cleared (login preserved)');
    return true;
  } catch (error) {
    console.error('❌ Error clearing cache:', error);
    return false;
  }
};

/**
 * Clear all cache and reload page
 */
export const clearAllCacheAndReload = () => {
  try {
    // Clear localStorage
    localStorage.clear();
    
    // Clear sessionStorage
    sessionStorage.clear();
    
    // Clear cookies (if any)
    document.cookie.split(";").forEach((c) => {
      document.cookie = c
        .replace(/^ +/, "")
        .replace(/=.*/, "=;expires=" + new Date().toUTCString() + ";path=/");
    });
    
    console.log('✅ All cache cleared');
    
    // Reload page with cache bypass
    window.location.reload(true);
    
    return true;
  } catch (error) {
    console.error('❌ Error clearing cache:', error);
    return false;
  }
};

/**
 * Get cache size information
 */
export const getCacheInfo = () => {
  try {
    let totalSize = 0;
    let itemCount = 0;
    
    for (let key in localStorage) {
      if (localStorage.hasOwnProperty(key)) {
        totalSize += localStorage[key].length + key.length;
        itemCount++;
      }
    }
    
    return {
      itemCount,
      sizeKB: (totalSize / 1024).toFixed(2),
      sizeMB: (totalSize / 1024 / 1024).toFixed(2)
    };
  } catch (error) {
    console.error('❌ Error getting cache info:', error);
    return null;
  }
};

/**
 * Clear specific cache keys by pattern
 */
export const clearCacheByPattern = (pattern) => {
  try {
    const keysToRemove = [];
    
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.includes(pattern)) {
        keysToRemove.push(key);
      }
    }
    
    keysToRemove.forEach(key => localStorage.removeItem(key));
    
    console.log(`✅ Cleared ${keysToRemove.length} items matching pattern: ${pattern}`);
    return keysToRemove.length;
  } catch (error) {
    console.error('❌ Error clearing cache by pattern:', error);
    return 0;
  }
};

export default {
  clearLocalStorage,
  clearSessionStorage,
  clearCacheKeepLogin,
  clearAllCacheAndReload,
  getCacheInfo,
  clearCacheByPattern
};

