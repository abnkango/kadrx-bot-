#!/bin/bash
# ============================================
# KadrX Bot Runner - دورة كل 60 دقيقة
# التشغيل: bash run_bot.sh
# الإيقاف: Ctrl+C
# بالخلفية: nohup bash run_bot.sh > bot.log 2>&1 &
# ============================================

CYCLE_MINUTES=60

while true; do
    echo ""
    echo "=================================================="
    echo "🔄 دورة جديدة: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "=================================================="
    
    echo ""
    echo "---------- [1/2] الاستخراج والتصنيف ----------"
    python fetch_classify.py 2>&1 | tee -a bot.log
    
    echo ""
    echo "---------- [2/2] التعليق ----------"
    python commenter.py 2>&1 | tee -a bot.log
    
    echo ""
    echo "💤 نوم ${CYCLE_MINUTES} دقيقة... (Ctrl+C للإيقاف)"
    sleep $((CYCLE_MINUTES * 60))
done
