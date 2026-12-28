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
       !h->pairedAt||time<h->pairedAt+.6||time-h->started>=10||CACurrentMediaTime()-time>.85||
       ![self usesWindowEvents]||![postedFen isEqual:h->fen]||h->session!=sourceSession||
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
    return h&&h==currentHand&&(h->sourceOnly||(h->selectionObserved&&[postedFen isEqual:h->fen]))&&
           !h->consumed&&h->baseline&&
           h->session==sourceSession&&armedKey&&!moveHeld&&!paused&&!suspended&&stream&&latest&&
           !inputInFlight&&!seriesDelivering&&(!matchAt||CACurrentMediaTime()-matchAt>=2.5)&&
           engine.running&&[lastFen isEqual:h->fen]&&[lastBest isEqual:h->move]&&
           (!engineSession||([searchArm isEqual:armedKey]&&[searchTask isEqual:h->task]&&[searchRole isEqual:@"move"]))&&
           ![self inputUnavailable]&&CACurrentMediaTime()-h->started<12;
}
-(void)reviewHand:(NSDictionary*)a reply:(Reply)reply {
    QMMoveHand *h=currentHand;
    if(![self ownsHand:h options:a]||(!h->sourceOnly&&!h->selectionObserved)||h->consumed||h->checks>=5){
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
    const int epoch=inputEpoch.load(),scanVersion=version.load();
    CGRect region=manual;NSInteger reader=skin;
    [self nextWindowFrame:^(CGImageRef image,double stamp){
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
                    bool same=h->votes&&epoch==h->epoch&&CGRectEqualToRect(h->bounds,rect)&&
                              stamp-h->lastStamp<2.2&&MoveEvidence::consistent(h->seen,next,originIndex);
                    if(!same){h->votes=0;h->firstVote=stamp;}
                    h->votes=selected?h->votes+1:0;
                    h->sequence=seq;h->lastStamp=stamp;h->bounds=rect;
                    h->epoch=epoch;h->seen=next;h->frame=fresh;
                    if(h->votes>=2&&stamp-h->firstVote>=.16)
                        h->permit=NSUUID.UUID.UUIDString;
                    // 识别结果交给原有棋规层验证整盘；回执只能绑定本手的原始着法。
                    reply(@{@"frame":fresh,@"sequence":@(seq),@"selected":@(selected),
                            @"permit":h->permit?:@""},nil);
                });
            }
        });
    }];
}
-(void)landHand:(NSDictionary*)a reply:(Reply)reply {
    QMMoveHand *h=currentHand;
    if(![self ownsHand:h options:a]||![self mayLand:h]||h->reviewing||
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
        auto last=MoveEvidence::capture(latest,h->frame);
        if(!MoveEvidence::consistent(h->seen,last,originIndex)||!MoveEvidence::selected(h->baseline,last,originIndex,true)){
            h->permit=nil;h->votes=0;reply(@{@"landed":@NO},nil);return;
        }
    }
    // 先消费凭据再投递。无论最初只发了起点，还是目标吞掉了第二个点，
    // 都只允许在确认原子仍选中时补一次终点，不存在重发起点的路径。
    h->consumed=YES;h->permit=nil;
    const BOOL sent=[self sendBoardPoint:pair.destination bounds:h->bounds];
    releasedAfter=CACurrentMediaTime()+.09;
    if(sent){
        ++inputSequence;h->sourceOnly=NO;postedFen=h->fen;
    }
    h->seen.reset();h->baseline.reset();h->frame=nil;
    reply(@{@"landed":@(sent),@"retired":@YES},nil);
}
