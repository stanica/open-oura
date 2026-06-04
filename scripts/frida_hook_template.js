// GENERIC Frida hook template - capture arguments/return values of any Java method.
//
// This is a neutral teaching skeleton, not a turnkey capture script for any specific app. You fill in
// TARGETS with the class+method you want to observe. Use it on software you own / are authorized to
// instrument. Do NOT redistribute app-specific capture scripts that unlock or exfiltrate someone
// else's proprietary data - keep those local (see the redistribution reference).
//
// What it does: for each target, hooks every overload, logs the call with hex/base64 of byte[] args and
// return values, and (optionally) writes large byte[] returns to the app's own files dir so a binary
// blob survives an adb drop. byte[] is the common currency in BLE / crypto / model code, which is why
// the helpers focus on it.
//
// Run (rooted device + frida-server, or a frida-gadget-repackaged app):
//   frida -U -f <package> -l scripts/frida_hook_template.js --no-pause
//   # or attach:  frida -U <package> -l scripts/frida_hook_template.js
//
// Typical reverse-engineering uses (you supply the class/method names from jadx):
//   - a crypto call (e.g. javax.crypto.Cipher.doFinal) to see plaintext <-> ciphertext pairs
//   - a model/asset loader to dump a decrypted file the moment it is produced
//   - an event/parse entry point to capture raw input bytes alongside decoded output

'use strict';

// 1) EDIT THIS: list the methods to observe. Leave `method` null to hook ALL methods of the class.
var TARGETS = [
    { clazz: 'java.lang.String', method: 'getBytes' },   // harmless demo target; replace with yours
    // { clazz: 'some.pkg.SomeClass', method: 'someMethod' },
    // { clazz: 'some.pkg.OtherClass', method: null },    // null = hook every method
];

// 2) Optional: write byte[] return values larger than this (bytes) to a file. 0 disables.
var DUMP_MIN_BYTES = 0;

function hex(bytes) {
    if (bytes === null) return 'null';
    var out = '';
    for (var i = 0; i < bytes.length && i < 64; i++) {
        out += ('0' + (bytes[i] & 0xff).toString(16)).slice(-2);
    }
    return out + (bytes.length > 64 ? '... (' + bytes.length + 'B)' : '');
}

function describe(v) {
    if (v === null || v === undefined) return String(v);
    try {
        if (v.$className === '[B' || (v.length !== undefined && v.constructor && v.constructor.name === '')) {
            return 'byte[' + v.length + ']=' + hex(v);
        }
    } catch (e) { /* fall through */ }
    return '' + v;
}

function dumpBytes(tag, bytes) {
    if (!DUMP_MIN_BYTES || bytes === null || bytes.length < DUMP_MIN_BYTES) return;
    try {
        var ctx = Java.use('android.app.ActivityThread').currentApplication().getApplicationContext();
        var dir = ctx.getFilesDir().getAbsolutePath();
        var path = dir + '/hook_dump_' + tag + '_' + bytes.length + '.bin';
        var FOS = Java.use('java.io.FileOutputStream');
        var fos = FOS.$new(path);
        fos.write(bytes);
        fos.close();
        console.log('[dump] wrote ' + path);
    } catch (e) {
        console.log('[dump] failed: ' + e);
    }
}

function hookMethod(clazz, overload, name) {
    overload.implementation = function () {
        var argline = [];
        for (var i = 0; i < arguments.length; i++) argline.push(describe(arguments[i]));
        var ret = overload.apply(this, arguments);
        console.log('[hook] ' + name + '(' + argline.join(', ') + ') -> ' + describe(ret));
        try { if (ret && ret.length !== undefined) dumpBytes(name, ret); } catch (e) {}
        return ret;
    };
}

Java.perform(function () {
    TARGETS.forEach(function (t) {
        try {
            var C = Java.use(t.clazz);
            var methods = t.method
                ? [t.method]
                : C.class.getDeclaredMethods().map(function (m) { return m.getName(); });
            var seen = {};
            methods.forEach(function (mName) {
                if (seen[mName]) return;
                seen[mName] = true;
                var overloads = C[mName] ? C[mName].overloads : [];
                overloads.forEach(function (ov) {
                    hookMethod(C, ov, t.clazz + '.' + mName);
                });
            });
            console.log('[+] hooked ' + t.clazz + (t.method ? '.' + t.method : ' (all methods)'));
        } catch (e) {
            console.log('[-] could not hook ' + t.clazz + ': ' + e);
        }
    });
    console.log('[*] generic hook template armed - edit TARGETS for your own RE.');
});
