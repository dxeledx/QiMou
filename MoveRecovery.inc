// 所有手次状态都在主队列修改。新帧推理结束时必须重新核对授权、局号和目标窗口。
-(void)forgetHand {
    currentHand=nil;
}
-(BOOL)ownsHand:(QMMoveHand*)h options:(NSDictionary*)a {
    return h&&h==currentHand&&h->session==sourceSession&&stream&&[armedKey isEqual:a[@"key"]]&&
           [h->token isEqual:a[@"hand"]]&&[h->move isEqual:a[@"move"]]&&[h->fen isEqual:a[@"fen"]];
}
-(void)closeHand:(NSDictionary*)a reply:(Reply)reply {
    if([self ownsHand:currentHand options:a]){
        // 已观察到实际棋盘前进。仅回收旧凭据，不能因延迟的回读通知而取消新手。
        [self forgetHand];
    }
    reply(@YES,nil);
}
// 从日常跟随中找第一条选中证据，不为一张未变化的画面反复发起复核。
// 观察只绑定这一次已投递的手次；不授予落子许可，后续还要两帧、整盘和引擎共同确认。
-(NSString*)selectedHandInFrame:(CGImageRef)image result:(NSDictionary*)frame time:(double)time {
    QMMoveHand *h=currentHand;
    if(!h||h->sourceOnly||h->consumed||h->selectionObserved||!h->baseline||
       !h->pairedAt||time<h->pairedAt+.6||time-h->started>=19.5||CACurrentMediaTime()-time>.85||
       !h->audit||![postedFen isEqual:h->fen]||h->session!=sourceSession||
       !armedKey||moveHeld||paused||suspended||inputInFlight)return nil;
    const int from=MoveEvidence::squareIndex(h->move,h->flipped);
    const bool lifted=MoveEvidence::lifted(frame[@"jj"][@"squares"],from)||MoveEvidence::lifted(frame[@"woodCheck"],from);
    if(frame[@"error"]||[frame[@"covered"]boolValue])return nil;
    // 初筛按落子前网格观察光圈，防止识别框自身漂移制造变化；复查再用两张独立新图拟合。
    auto observed=MoveEvidence::capture(image,h->frame);
    if(!observed)observed=MoveEvidence::capture(image,frame);
    if(!MoveEvidence::selected(h->baseline,observed,from,lifted))return nil;
    h->selectionObserved=YES;
    return h->token;
}
-(BOOL)mayLand:(QMMoveHand*)h {
    return h&&h==currentHand&&(h->sourceOnly||((h->selectionObserved||h->audit)&&[postedFen isEqual:h->fen]))&&
           !h->consumed&&h->baseline&&
           h->session==sourceSession&&armedKey&&!moveHeld&&!paused&&!suspended&&stream&&latest&&
           !inputInFlight&&!seriesDelivering&&(!matchAt||CACurrentMediaTime()-matchAt>=2.5)&&
           engine.running&&[lastFen isEqual:h->fen]&&[lastBest isEqual:h->move]&&
           (!engineSession||([searchArm isEqual:armedKey]&&[searchTask isEqual:h->task]&&[searchRole isEqual:@"move"]))&&
           ![self inputUnavailable]&&CACurrentMediaTime()-h->started<22;
}
-(void)reviewHand:(NSDictionary*)a reply:(Reply)reply {
    QMMoveHand *h=currentHand;
    if(![self ownsHand:h options:a]||(!h->sourceOnly&&!h->selectionObserved&&!h->audit)||h->consumed||h->checks>=9){
        reply(@{@"retired":@YES},nil);return;
    }
    NSString *access=[self inputError:inputRoute];
    if(access){reply(nil,access);return;}
    CGRect rect=visibleBounds(mirrorID,mirrorPID);
    if(h->reviewing||![self mayLand:h]||CGRectIsEmpty(rect)||waitingFrame){
        if([self inputUnavailable]||CGRectIsEmpty(rect))inputBlocker=@"window";
        h->votes=0;h->permit=nil;reply(@{@"waiting":@YES},nil);return;
    }
    h->reviewing=YES;h->permit=nil;h->checks++;
    const auto baseline=h->baseline;
    NSDictionary *reference=h->originFrame;
    const int epoch=inputEpoch.load(),scanVersion=version.load();
    CGRect region=manual;NSInteger reader=skin;
    // 帧号和时间戳必须都比上一票更新。缩略图、旧缓存与重复解码不提供第二票。
    WindowFrameReply inspect=^(CGImageRef image,double stamp){
        if(!image||![self ownsHand:h options:a]||![self mayLand:h]||
           epoch!=self->inputEpoch.load()||scanVersion!=self->version.load()||
           stamp<=h->lastStamp||self->captureSequence<=h->sequence){
            h->reviewing=NO;h->votes=0;reply(@{@"waiting":@YES},nil);return;
        }
        const NSUInteger seq=self->captureSequence;
        id saved=CFBridgingRelease(CGImageRetain(image));
        dispatch_async(self->inference,^{
            @autoreleasepool {
                NSDictionary *fresh=nil;
                CGImageRef img=(__bridge CGImageRef)saved;
                try {
                    if(self->detector&&scanVersion==self->version.load())
                        fresh=scanFrame(*self->detector,img,region,reader,true);
                }catch(const std::exception &e){fresh=nil;}
                auto next=MoveEvidence::capture(img,fresh);
                // 两帧的模型拟合坐标即使只漂移一两个像素，直接比较也可能误判为整盘变化。
                // 独立确认新网格与旧网格一致后，在原有像素位置重新采样；点击仍用最新坐标。
                if(reference && MoveEvidence::sameGrid(baseline,next) &&
                   CGSizeEqualToSize(baseline->imageSize,next->imageSize))
                    next=MoveEvidence::capture(img,reference);
                asyncMain(^{
                    h->reviewing=NO;
                    if(!next||![self ownsHand:h options:a]||![self mayLand:h]||
                       scanVersion!=self->version.load()||epoch!=self->inputEpoch.load()||
                       CACurrentMediaTime()-stamp>.82||
                       !CGRectEqualToRect(rect,visibleBounds(self->mirrorID,self->mirrorPID))){
                        h->votes=0;reply(@{@"waiting":@YES},nil);return;
                    }
                    int originIndex=MoveEvidence::squareIndex(h->move,h->flipped);
                    bool raised=MoveEvidence::lifted(fresh[@"jj"][@"squares"],originIndex)||
                                MoveEvidence::lifted(fresh[@"woodCheck"],originIndex);
                    bool selected=MoveEvidence::selected(h->baseline,next,originIndex,raised);
                    if(selected)h->selectionObserved=YES;
                    const int dest=MoveEvidence::squareIndex(h->move,h->flipped,2);
                    const bool repeat=h->audit&&!h->selectionObserved&&!h->sourceOnly&&
                        stamp-h->pairedAt>=1.2&&MoveEvidence::unchanged(h->baseline,next,originIndex,dest,fresh);
                    bool same=h->votes&&h->repeatPair==repeat&&epoch==h->epoch&&CGRectEqualToRect(h->bounds,rect)&&
                              stamp-h->lastStamp<2.2&&MoveEvidence::consistent(h->seen,next,originIndex);
                    if(!same){h->votes=0;h->firstVote=stamp;}
                    h->repeatPair=repeat;h->votes=(selected||repeat)?h->votes+1:0;
                    h->sequence=seq;h->lastStamp=stamp;h->bounds=rect;
                    h->epoch=epoch;h->seen=next;h->frame=fresh;
                    if((selected&&h->votes>=2&&stamp-h->firstVote>=.16)||
                       (repeat&&h->votes>=3&&stamp-h->firstVote>=.68&&stamp-h->pairedAt>=2.05))
                        h->permit=NSUUID.UUID.UUIDString;
                    // 识别结果交给原有棋规层验证整盘；回执只能绑定本手的原始着法。
                    reply(@{@"frame":fresh,@"sequence":@(seq),@"selected":@(selected),@"unchanged":@(repeat),
                            @"permit":h->permit?:@""},nil);
                });
            }
        });
    };
    const double now=CACurrentMediaTime();
    if(h->audit&&latest&&captureSequence>h->sequence&&lastCapture>h->pairedAt+.58&&
       lastCapture>h->lastStamp+.16&&now-lastCapture<.30)inspect(latest,lastCapture);
    else [self nextWindowFrame:inspect];
}
-(void)landHand:(NSDictionary*)a reply:(Reply)reply {
    QMMoveHand *h=currentHand;
    if(![self ownsHand:h options:a]||![self mayLand:h]||h->reviewing||
       h->repeatPair!=[a[@"repeatPair"]boolValue]||
       (h->repeatPair&&(!h->audit||h->votes<3||h->selectionObserved||h->sourceOnly))||
       ![h->permit isEqual:a[@"permit"]]||h->votes<2||h->epoch!=inputEpoch.load()||
       h->sequence!=[a[@"sequence"]unsignedIntegerValue]||CACurrentMediaTime()-h->lastStamp>.9){
        reply(@{@"landed":@NO},nil);return;
    }
    NSString *access=[self inputError:inputRoute];
    if(access){reply(nil,access);return;}
    ClickPair pair{};
    if(!chessCoordinates(h->frame,a[@"grid"],h->move,h->flipped,h->bounds,pair)||
       [self ensureWindow:h->bounds taps:pair]||
       ([inputRoute isEqual:@"ax"]&&!canPressSquares(pair,mirrorPID,MIN(h->bounds.size.width,h->bounds.size.height)*.19))){
        h->permit=nil;reply(@{@"landed":@NO},nil);return;
    }
    if(captureSequence!=h->sequence){
        int originIndex=MoveEvidence::squareIndex(h->move,h->flipped);
        auto last=MoveEvidence::capture(latest,h->originFrame?:h->frame);
        const int dest=MoveEvidence::squareIndex(h->move,h->flipped,2);
        const bool valid=h->repeatPair?MoveEvidence::unchanged(h->baseline,last,originIndex,dest,h->frame):
            MoveEvidence::selected(h->baseline,last,originIndex,true);
        if(!valid||!MoveEvidence::consistent(h->seen,last,originIndex)){
            h->permit=nil;h->votes=0;reply(@{@"landed":@NO},nil);return;
        }
    }
    // 先消费原生凭据。重试始终在原进程内慢速定向，不能抢前台、切换设备或开启下一轮重试。
    h->consumed=YES;h->permit=nil;
    if(h->repeatPair){
        const BOOL background=![inputRoute isEqual:@"direct"];
        if(!postWindowClick(pair.source,mirrorID,mirrorPID,h->bounds,background,78)){
            reply(@{@"retired":@YES},nil);return;
        }
        ++inputSequence;
        NSString *request=NSUUID.UUID.UUIDString;
        inputInFlight=request;
        const int scanVersion=version.load();
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW,390*NSEC_PER_MSEC),dispatch_get_main_queue(),^{
            const bool owns=[request isEqual:self->inputInFlight];
            if(owns){self->inputInFlight=nil;self->releasedAfter=CACurrentMediaTime()+.13;}
            bool ok=owns&&[self ownsHand:h options:a]&&h->epoch==self->inputEpoch.load()&&
                scanVersion==self->version.load()&&[self->lastFen isEqual:h->fen]&&
                [self->lastBest isEqual:h->move]&&[self->searchTask isEqual:h->task]&&
                [self->postedFen isEqual:h->fen]&&![self ensureWindow:h->bounds taps:pair]&&
                CACurrentMediaTime()-h->lastStamp<1.3;
            if(ok){
                auto latestBoard=MoveEvidence::capture(self->latest,h->originFrame?:h->frame);
                ok=!MoveEvidence::changedUnderMove(h->baseline,latestBoard,
                    MoveEvidence::squareIndex(h->move,h->flipped),MoveEvidence::squareIndex(h->move,h->flipped,2))&&
                    postWindowClick(pair.destination,self->mirrorID,self->mirrorPID,h->bounds,background,70);
            }
            h->seen.reset();h->baseline.reset();h->originFrame=h->frame=nil;
            reply(@{@"landed":@(ok),@"retired":@YES},nil);
        });
        return;
    }
    const BOOL sent=h->audit?postWindowClick(pair.destination,mirrorID,mirrorPID,h->bounds,![inputRoute isEqual:@"direct"],70):
        [self sendBoardPoint:pair.destination bounds:h->bounds];
    releasedAfter=CACurrentMediaTime()+.09;
    if(sent){
        ++inputSequence;h->sourceOnly=NO;postedFen=h->fen;
    }
    h->seen.reset();h->baseline.reset();h->originFrame=h->frame=nil;
    reply(@{@"landed":@(sent),@"retired":@YES},nil);
}
