   if(border){
    // Estimate opacity from the full-resolution luma for dark ink and fine
    // light bow hair. Use chroma to disambiguate near-isoluminant edges.
    float Y=c.y(),B=bg.y(),diff=Y-B;
    float dark=sat((-diff-3.f)/max(40.f,B-30.f));
    float light=sat((diff-3.f)/max(24.f,236.f-B));
    float contrast=max(dark,light);
    float core=sat((a-.47f)/.51f);
    float coverage=max(contrast,a*(.16f+.84f*core));
    if(a>.94f && c.green()<8.f)coverage=1.f;
    if(a<.045f && abs(diff)<9)coverage=0;
    a=sat((coverage-.018f)/.965f);
    RGB un=bg+(c-bg)*(1.f/max(a,.14f));
    const float fy=clamp(B+diff/max(a,.12f),12.f,250.f);
    // Estimate fine-edge colour from its lightness after green spill removal.
    RGB ink=RGB{min(255.f,fy*1.10f+6),fy*.965f,max(0.f,fy*.84f-3)};
    float spill=sat((c.green()+6)/30.f);
    float mix=max(.66f*(1-a),spill*.95f);
    f=un*(1-mix)+ink*mix;
    if(c.green()>3)f.g=min(f.g,.72f*f.r+.28f*f.b);
   }
