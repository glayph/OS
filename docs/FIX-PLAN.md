<a id="top"></a>

<p align="center"><img src="assets/fixplan.svg" alt="Meow OS: সমস্যার তালিকা ও প্ল্যান" width="100%"/></p>

<p align="center"><a href="../README.md"><b>🏠 Home</b></a> · <a href="ANIMATION-SYSTEM.md"><b>🎞️ Animation</b></a> · <a href="ANIMATION-SNAP-ASSIST.md"><b>🪟 Snap Assist</b></a> · <a href="UI-DESIGN-SYSTEM.md"><b>🎨 UI System</b></a> · <a href="THEME-AUDIT-FIXES.md"><b>🌗 Theme Audit</b></a> · <a href="PERFORMANCE-AUDIT.md"><b>📈 Perf Audit</b></a> · <a href="FIX-PLAN.md"><b>🛠️ Fix Plan</b></a> · <a href="redesign/create-big-plan.md"><b>✨ Redesign</b></a></p>

# 🛠️ Meow OS: সমস্যার তালিকা ও প্ল্যান

<p align="center"><img src="assets/progress.svg" alt="18 of 26 done" width="100%"/></p>

পরীক্ষার পরিবেশ: Ubuntu 24.04, Xvfb ভার্চুয়াল স্ক্রিন, xfwm4 ও Meow OS shell (আসল হার্ডওয়্যার নয়)।
"দেখা" = স্ক্রিনশট বা পরিমাপে ধরা পড়েছে; "কোড" = সোর্স পড়ে পাওয়া।

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## ধাপ ১: টপ বার
- [x] ক্যালেন্ডার ২৫px বারের ভেতরে কাটা পড়ে, দেখা যায় না (দেখা)
- [x] রেজোলিউশন/মনিটর বদলালে টপ বার ও ওয়ালপেপার আগের মাপেই থাকে (কোড)
- [x] ঘড়ি ৫ সেকেন্ড পর্যন্ত পিছিয়ে থাকে (কোড)
- [x] নেটওয়ার্ক না থাকলেও বা তার লাগানো থাকলেও Wi-Fi আইকন দেখায় (দেখা)
- [x] স্ট্যাটাস আইকন CSS scale-এর কারণে ঝাপসা (কোড)

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## ধাপ ২: ডক
- [x] Customize ইত্যাদি নিজস্ব উইন্ডোতে ভুল (সাধারণ) আইকন (দেখা)
- [x] টুলটিপ আটকে থাকে; প্রতিটি উইন্ডো ইভেন্টে সব বাটন নতুন করে তৈরি হয় (দেখা + কোড)
- [x] ফোকাস বদলালেই hover প্রিভিউ বন্ধ হয়ে যায় (কোড)
- [x] প্রতি রিফ্রেশে xprop প্রসেস চালু হয়, zombie থেকে যায় (দেখা)
- [x] Super কী / শর্টকাটে মেনু খুলতে আগে নতুন Python+GTK চালু হয়, প্রায় ১৪৫ms দেরি (দেখা)
- [x] রঙিন ঝালর ও দুইবার আঁকা টুলটিপ লেখা (দেখা)
- [x] রাইট-ক্লিক মেনু প্রতিবার মেমোরিতে থেকে যায় (কোড)

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## ধাপ ৩: কন্ট্রোল সেন্টার
- [x] Wi-Fi/Focus কার্ডে ফাঁকা জায়গা ও অসমান লেআউট (দেখা)
- [x] স্লাইডার ও টগল UI থ্রেডে কমান্ড চালায়, তাই আটকে আটকে চলে (কোড)
- [x] সফটওয়্যার ব্রাইটনেস ও Night light একে অন্যকে বাতিল করে (কোড)
- [x] বাটনে আবার ক্লিক করলে বন্ধ না হয়ে আবার খুলতে পারে; শর্টকাটে খুললে ফোকাস পায় না (কোড)
- [x] Wi-Fi/সাউন্ড ডিভাইস না থাকলে কিছু বোঝা যায় না; স্লাইডারে মান নেই (দেখা)

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## ধাপ ৪: ব্রাউজার
- [x] Epiphany সরিয়ে একমাত্র ব্রাউজার Chromium (Ubuntu, Arch)

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## ধাপ ৫: ইউনিভার্সাল টাইটেল বার
- [ ] GTK অ্যাপের নিজস্ব (client-side) বার বন্ধ করে সবার জন্য xfwm4 বার
- [ ] ডানদিকে ছোট চৌকো দাগ (menu বাটন) (দেখা)
- [ ] ছোট বাটন, নিষ্ক্রিয় উইন্ডোতে প্রায় অদৃশ্য (দেখা)
- [ ] ডিফল্ট + নিজের মতো কাস্টমাইজ/মড করার ব্যবস্থা

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## ধাপ ৬: পারফরম্যান্স ও মেমোরি
- [ ] পপআপ খুললেই `pgrep`; blur চালু থাকলে প্রতি ফ্রেমে window shape হিসাব (কোড)
- [ ] প্রতি ৩ সেকেন্ডে পুরো সক্রিয় উইন্ডোর ছবি তোলা (কোড)
- [ ] Alt+Tab / Task view বন্ধের পরও ফুল-স্ক্রিন ছবি মেমোরিতে থাকে (কোড)
- [ ] যেকোনো সেটিং বদলে ওয়ালপেপার আবার লোড হয় (কোড)

পরিমাপ (পরিবর্তনের আগে, blur ছাড়া): ডক শুরুতে ৬৭ MB RSS; কন্ট্রোল সেন্টার ৬০ বার ও স্টার্ট মেনু ৪০ বার
খোলা-বন্ধের পর ৮০ MB-তে স্থির। এই পরীক্ষায় ধারাবাহিক মেমোরি লিক ধরা পড়েনি।

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
