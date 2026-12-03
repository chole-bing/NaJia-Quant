# P-B.1 剥离日志

- 原始行数：118
- 剥离后行数：76
- 比例：0.6441（**仅记录，不作判定**）
- 残留命中：0（判据是这一项 == 0）

| 行号 | 原内容 | 动作 | 原因 |
|---|---|---|---|
| 127 | `{无区间提示引用已完成K线,避免新K线刚开始时误报}` | 删注释 | step1：{...} 块注释 |
| 41 | `STICKLINE(REF(HSTATE,1)AND RDY,80,100,4,0),COLOR222266;` | 整行删 | step2：行首画图函数 STICKLINE |
| 42 | `STICKLINE(REF(LSTATE,1)AND RDY,0,20,4,0),COLOR664422;` | 整行删 | step2：行首画图函数 STICKLINE |
| 91 | `STICKLINE(PUP,-10,-16,4,0),COLOR6060FF;` | 整行删 | step2：行首画图函数 STICKLINE |
| 92 | `STICKLINE(PDN,-10,-16,4,0),COLOR66DD66;` | 整行删 | step2：行首画图函数 STICKLINE |
| 93 | `STICKLINE(PMIX,-10,-16,4,0),COLOR8C7F77;` | 整行删 | step2：行首画图函数 STICKLINE |
| 94 | `STICKLINE(USTART,-10,-22,0,0),COLOR6060FF;` | 整行删 | step2：行首画图函数 STICKLINE |
| 95 | `STICKLINE(DSTART,-10,-22,0,0),COLOR66DD66;` | 整行删 | step2：行首画图函数 STICKLINE |
| 96 | `STICKLINE(OSTART,-10,-22,0,0),COLORBBBBBB;` | 整行删 | step2：行首画图函数 STICKLINE |
| 105 | `DRAWTEXT(BSIG AND PUP,5,'上行回升'),COLOR6060FF;` | 整行删 | step2：行首画图函数 DRAWTEXT |
| 106 | `DRAWTEXT(BSIG AND PDN,5,'下行反抽'),COLOR99CC99;` | 整行删 | step2：行首画图函数 DRAWTEXT |
| 107 | `DRAWTEXT(BSIG AND PMIX,5,'回升观察'),COLORB0B0FF;` | 整行删 | step2：行首画图函数 DRAWTEXT |
| 108 | `DRAWTEXT(SSIG AND PUP,95,'上行回调'),COLOR9090FF;` | 整行删 | step2：行首画图函数 DRAWTEXT |
| 109 | `DRAWTEXT(SSIG AND PDN,95,'下行回落'),COLOR66DD66;` | 整行删 | step2：行首画图函数 DRAWTEXT |
| 110 | `DRAWTEXT(SSIG AND PMIX,95,'回落观察'),COLORBBEEBB;` | 整行删 | step2：行首画图函数 DRAWTEXT |
| 116 | `DRAWTEXT_FIX(ISLASTBAR AND SHOWOK AND PMIN<10,0.01,0.02,0,STRCAT(PTXT,STRCAT('0',CON2STR(PMIN,0)))),COLORWHITE;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 117 | `DRAWTEXT_FIX(ISLASTBAR AND SHOWOK AND PMIN>=10,0.01,0.02,0,STRCAT(PTXT,CON2STR(PMIN,0))),COLORWHITE;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 118 | `DRAWTEXT_FIX(ISLASTBAR AND SHOWOK=0,0.01,0.02,0,'KDT15V5:有效历史预热中,约需60根'),COLORYELLOW;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 119 | `DRAWTEXT_FIX(ISLASTBAR AND PUP,0.01,0.10,0,'价格环境:上行;红色带'),COLOR6060FF;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 120 | `DRAWTEXT_FIX(ISLASTBAR AND PDN,0.01,0.10,0,'价格环境:下行;绿色带'),COLOR66DD66;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 121 | `DRAWTEXT_FIX(ISLASTBAR AND PMIX,0.01,0.10,0,'价格环境:方向观察;灰色带'),COLORBBBBBB;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 122 | `DRAWTEXT_FIX(ISLASTBAR AND SHOWOK,0.01,0.18,0,STRCAT('本段已确认:',STRCAT(CON2STR(AGE,0),STRCAT('根/',STRCAT(CON2STR(AGE*15,0),'交易分钟;非剩余时长'))))),COLORWHITE;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 124 | `DRAWTEXT_FIX(ISLASTBAR AND GPDAY AND DB<2,0.01,0.26,0,'显著跳开:前两根观察中,暂不显示普通提示'),COLORYELLOW;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 125 | `DRAWTEXT_FIX(ISLASTBAR AND GUP AND DB>=2,0.01,0.26,0,'今日显著高开;开盘观察已结束,仍须确认价格结构'),COLORYELLOW;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 126 | `DRAWTEXT_FIX(ISLASTBAR AND GDN AND DB>=2,0.01,0.26,0,'今日显著低开;开盘观察已结束,仍须确认价格结构'),COLORYELLOW;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 128 | `DRAWTEXT_FIX(ISLASTBAR AND SHOWOK AND REF(RVALID,1)=0,0.01,0.34,0,'已收盘9根区间无波动:RSV沿用,暂停新候选'),COLORYELLOW;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 129 | `DRAWTEXT_FIX(ISLASTBAR AND SHOWOK AND REF(RVALID,1)AND REF(VOK,1)=0,0.01,0.34,0,'近两根有单价K线或无成交:暂停新候选'),COLORYELLOW;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 130 | `DRAWTEXT_FIX(ISLASTBAR AND PERIOD<>2,0.01,0.42,0,'请切换15分钟;本方案不适用于当前周期'),COLORYELLOW;` | 整行删 | step2：行首画图函数 DRAWTEXT_FIX |
| 98 | `K:KV,COLORWHITE;` | 删修饰 | step5：去掉 NODRAW / 颜色 / 线型（表达式保留） |
| 99 | `D:DV,COLORYELLOW,LINETHICK2;` | 删修饰 | step5：去掉 NODRAW / 颜色 / 线型（表达式保留） |
| 100 | `J:JV,COLORRED,NODRAW;` | 删修饰 | step5：去掉 NODRAW / 颜色 / 线型（表达式保留） |
| 101 | `20,COLORGREEN,DOTLINE;` | 删修饰 | step5：去掉 NODRAW / 颜色 / 线型（表达式保留） |
| 102 | `50,COLORGRAY,DOTLINE;` | 删修饰 | step5：去掉 NODRAW / 颜色 / 线型（表达式保留） |
| 103 | `80,COLORRED,DOTLINE;` | 删修饰 | step5：去掉 NODRAW / 颜色 / 线型（表达式保留） |
| 115 | `PTXT:=STRCAT('KDT15V5 确认:',STRCAT(CON2STR(PDAT,0),STRCAT(' ',STRCAT(CON2STR(PHR,0),':'))));` | 删段 | step6：删除文字拼接调用 ×3 |
| 39 | `HSTATE:=COUNT(HENT,0)>0 AND BARSLAST(HENT)<BARSLAST(HRESET);` | 整行删 | step7：HSTATE 从未被引用 |
| 40 | `LSTATE:=COUNT(LENT,0)>0 AND BARSLAST(LENT)<BARSLAST(LRESET);` | 整行删 | step7：LSTATE 从未被引用 |
| 53 | `GUP:=GPDAY AND OP0>PC0;` | 整行删 | step7：GUP 从未被引用 |
| 54 | `GDN:=GPDAY AND OP0<PC0;` | 整行删 | step7：GDN 从未被引用 |
| 71 | `BSIG:=FILTER(BC,CD);` | 整行删 | step7：BSIG 从未被引用 |
| 72 | `SSIG:=FILTER(SC,CD);` | 整行删 | step7：SSIG 从未被引用 |
| 85 | `AGE:=REF(AGE0,1);` | 整行删 | step7：AGE 从未被引用 |
| 87 | `USTART:=TURN AND PUP;` | 整行删 | step7：USTART 从未被引用 |
| 88 | `DSTART:=TURN AND PDN;` | 整行删 | step7：DSTART 从未被引用 |
| 89 | `OSTART:=TURN AND PMIX;` | 整行删 | step7：OSTART 从未被引用 |
| 112 | `PDAT:=REF(DATE,1)+19000000;` | 整行删 | step7：PDAT 从未被引用 |
| 113 | `PHR:=INTPART(REF(TIME,1)/100);` | 整行删 | step7：PHR 从未被引用 |
| 114 | `PMIN:=MOD(REF(TIME,1),100);` | 整行删 | step7：PMIN 从未被引用 |
| 0 | `` | 整行删 | step7：PTXT 的右值被 step6 抹空，残句剔除（D2） |
