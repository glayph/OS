# CustomOS Web: প্ল্যান

Epiphany-র বদলে WebKitGTK-এর ওপর নিজস্ব browser, অন্য অ্যাপগুলোর মতো একই সাজে।

| অংশ | option |
|---|---|
| Navigate | back, forward, reload, stop, home, address bar (URL বা search) |
| Tabs | new, close, আগের/পরের, বন্ধ tab ফেরানো, private window |
| Saved | bookmark, bookmarks তালিকা, history, downloads |
| Page | find, print, source দেখা, link copy |
| View | zoom, full screen, toolbar ও group hide/unhide |
| Privacy | third-party cookie বন্ধ, tracking prevention, JavaScript on/off, data মোছা, search engine বাছাই |

## নিরাপত্তা
- WebKit sandbox চালু, ভুল HTTPS certificate হলে page খুলবে না।
- camera, microphone, location চাইলে আগে জিজ্ঞেস করবে।
- popup নিজে থেকে খুলবে না। Private window history রাখবে না।

## ধাপ
১. browser কোড, ২. default করা ও dock-এ pin, ৩. প্রতিটি command test, ৪. push।
