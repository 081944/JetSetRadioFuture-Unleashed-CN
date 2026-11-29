package com.jumatt.jsrfunleashed;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.util.Log;

import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;

/**
 * Resolves the game's root data folder.
 *
 * Matches the shared /sdcard/Games/<folder>/ layout used by NX2A and companion
 * ports: when All files access is granted, scans immediate subdirectories of
 * /sdcard/Games for a titleid.txt matching JSRF's Xbox title ID (5345000A) or
 * this app's package name. If found, that folder holds game/, save/, Logs/,
 * and settings. Otherwise falls back to getExternalFilesDir(null).
 */
final class GameStorage {
    static final String TITLE_ID = "5345000A";
    static final String GAMES_ROOT = "/sdcard/Games";

    private static final String TAG = "JSRF";

    private GameStorage() {}

    static boolean hasAllFilesAccess(Context c) {
        if (Build.VERSION.SDK_INT >= 30) {
            return Environment.isExternalStorageManager();
        }
        return c.checkSelfPermission(Manifest.permission.READ_EXTERNAL_STORAGE)
                == PackageManager.PERMISSION_GRANTED;
    }

    static boolean openAllFilesAccessPage(Activity a) {
        Uri pkg = Uri.parse("package:" + a.getPackageName());
        String[] actions = Build.VERSION.SDK_INT >= 30
                ? new String[] {
                    android.provider.Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS
                }
                : new String[] {
                    android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS
                };
        for (String action : actions) {
            try {
                a.startActivity(new Intent(action, pkg));
                Log.i(TAG, "Opened storage permission page: " + action);
                return true;
            } catch (Exception e) {
                Log.w(TAG, "Could not open " + action + ": " + e.getMessage());
            }
        }
        return false;
    }

    static File localDataDir(Context c) {
        File ext = c.getExternalFilesDir(null);
        return ext != null ? ext : c.getFilesDir();
    }

    static File findExternalGameRoot(Context c) {
        if (!hasAllFilesAccess(c)) return null;
        File base = new File(GAMES_ROOT);
        if (!base.isDirectory()) {
            base = new File(Environment.getExternalStorageDirectory(), "Games");
        }
        if (!base.isDirectory()) return null;
        File[] kids = base.listFiles();
        if (kids == null) return null;
        String pkg = c.getPackageName();
        for (File dir : kids) {
            String name = dir.getName();
            if (name.startsWith(".") || !dir.isDirectory()) continue;
            if (matchTitleId(dir, pkg)) return dir;
        }
        return null;
    }

    private static boolean matchTitleId(File dir, String packageName) {
        File f = new File(dir, "titleid.txt");
        if (!f.isFile()) return false;
        byte[] buf = new byte[256];
        int n;
        try (FileInputStream in = new FileInputStream(f)) {
            n = in.read(buf);
        } catch (Exception e) {
            return false;
        }
        if (n <= 0) return false;
        String text = new String(buf, 0, n, StandardCharsets.UTF_8);
        int s = 0;
        while (s < text.length() && isSpace(text.charAt(s))) s++;
        int e = s;
        while (e < text.length() && !isSpace(text.charAt(e))) e++;
        if (e <= s) return false;
        String token = text.substring(s, e);
        return token.equalsIgnoreCase(TITLE_ID) || token.equalsIgnoreCase(packageName);
    }

    private static boolean isSpace(char ch) {
        return ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n';
    }

    static File dataDir(Context c) {
        File ext = findExternalGameRoot(c);
        return ext != null ? ext : localDataDir(c);
    }

    static File gameDir(Context c) {
        return new File(dataDir(c), "game");
    }
}
