import React from 'react';
import {View,Text,TextInput,TouchableOpacity,Image,StyleSheet,ScrollView,Switch,Platform} from 'react-native';
import {Ionicons} from '@expo/vector-icons';

export const C={bg:'#E8F0ED',white:'#FFFFFF',green:'#007452',dark:'#14211D',muted:'#65756E',light:'#DFEEE7',line:'#D4E1DC',amber:'#F7B900',red:'#CB3333'};
export const S=StyleSheet.create({
  row:{flexDirection:'row',alignItems:'center',gap:10}, between:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',gap:8},
  title:{fontSize:25,fontWeight:'800',color:C.dark,letterSpacing:-.6}, h:{fontSize:18,fontWeight:'700',color:C.dark},
  p:{fontSize:14,color:C.dark,lineHeight:20}, muted:{fontSize:13,color:C.muted,lineHeight:18}, green:{color:C.green,fontWeight:'700'},
  card:{backgroundColor:C.white,borderRadius:17,padding:12,gap:9}, separator:{height:1,backgroundColor:C.line,marginVertical:8},
  section:{gap:12}, button:{minHeight:48,borderRadius:26,backgroundColor:C.green,paddingHorizontal:16,alignItems:'center',justifyContent:'center',flexDirection:'row',gap:8},
  input:{minHeight:49,backgroundColor:C.white,borderRadius:16,borderColor:C.line,borderWidth:1,paddingHorizontal:13,flexDirection:'row',alignItems:'center',gap:10},
  nav:{flexDirection:'row',backgroundColor:C.white,borderTopLeftRadius:20,borderTopRightRadius:20,paddingTop:8,paddingBottom:8,justifyContent:'space-around'},
  iconButton:{width:43,height:43,borderRadius:24,backgroundColor:C.white,alignItems:'center',justifyContent:'center'},
  image:{backgroundColor:C.light,borderRadius:12}, tag:{paddingHorizontal:10,paddingVertical:5,borderRadius:8,backgroundColor:C.light,alignSelf:'flex-start'},
});
import images from './images';
export function Icon({name,size=20,color=C.green}) {return <Ionicons name={name} size={size} color={color}/>;}
export function Photo({name,style,resizeMode='cover',label}){const source=Object.prototype.hasOwnProperty.call(images,name)?images[name]:(typeof name==='string'&&/^https?:\/\//i.test(name)?{uri:name}:null);return source?<Image accessibilityLabel={label||'Imagem'} source={source} resizeMode={resizeMode} style={[S.image,style]}/>:<View accessibilityLabel={label||'Sem imagem'} style={[S.image,style,{alignItems:'center',justifyContent:'center'}]}><Icon name="image-outline" size={28} color={C.muted}/></View>}
export function Logo({size=35,white=false}){return <Text style={{fontSize:size,letterSpacing:-1.7,color:white?C.white:C.green,fontWeight:'900'}}>kazy</Text>;}
export function Heading({children,large=false,style}){return <Text style={[large?S.title:S.h,style]}>{children}</Text>;}
export function Body({children,muted=false,style}){return <Text style={[muted?S.muted:S.p,style]}>{children}</Text>;}
export function Button({label,onPress,icon,secondary=false,outline=false,small=false,disabled=false,style,textStyle}){
 return <TouchableOpacity accessibilityRole="button" accessibilityLabel={label} disabled={disabled} onPress={onPress} style={[S.button,secondary&&{backgroundColor:C.light},outline&&{backgroundColor:C.white,borderWidth:1,borderColor:C.green},small&&{minHeight:36,paddingHorizontal:9},disabled&&{opacity:.45},style]} activeOpacity={0.77}>{icon&&<Icon name={icon} size={small?15:19} color={secondary||outline?C.green:C.white}/>}<Text style={[{fontSize:small?12:15,fontWeight:'700',color:secondary||outline?C.green:C.white,textAlign:'center'},textStyle]}>{label}</Text></TouchableOpacity>;
}
export function Circle({name,onPress,label}){return <TouchableOpacity accessibilityRole="button" accessibilityLabel={label||name} onPress={onPress} style={S.iconButton}><Icon name={name} color={C.dark}/></TouchableOpacity>;}
export function Field({label,icon,value,onChangeText,placeholder,secure=false,keyboardType='default',multiline=false}){return <View style={[S.input,multiline&&{alignItems:'flex-start',paddingTop:12,minHeight:85}]}>{icon&&<Icon name={icon} color={C.muted}/>}<TextInput accessibilityLabel={label} placeholder={placeholder||label} placeholderTextColor={C.muted} value={value} onChangeText={onChangeText} secureTextEntry={secure} keyboardType={keyboardType} multiline={multiline} autoCapitalize="none" style={{flex:1,fontSize:14,color:C.dark,paddingVertical:10,minHeight:42}}/></View>;}
export function Card({children,style}){return <View style={[S.card,style]}>{children}</View>;}
export function Divider(){return <View style={S.separator}/>;}
export function Stars({value='-',reviews}){return <View style={[S.row,{gap:4}]}><Icon name="star" size={14} color={C.amber}/><Text style={{fontSize:12,fontWeight:'600',color:C.dark}}>{value}{reviews!==undefined?' ('+reviews+' avaliações)':''}</Text></View>;}
export function Chip({label,selected,onPress,style}){return <TouchableOpacity accessibilityRole="button" accessibilityState={{selected}} onPress={onPress} style={[{borderRadius:21,paddingVertical:10,paddingHorizontal:12,backgroundColor:selected?C.green:C.white,alignItems:'center',justifyContent:'center'},style]}><Text style={{fontSize:12,fontWeight:'600',color:selected?C.white:C.dark,textAlign:'center'}}>{label}</Text></TouchableOpacity>;}
export function Tag({children}){return <View style={S.tag}><Text style={{color:C.green,fontSize:11,fontWeight:'700'}}>{children}</Text></View>;}
export function Row({icon,title,description,onPress}){return <TouchableOpacity accessibilityRole="button" onPress={onPress} style={[S.card,S.row,{minHeight:63}]}><Icon name={icon||'information-circle-outline'} size={23}/><View style={{flex:1}}><Text style={{fontWeight:'700',color:C.dark,fontSize:15}}>{title}</Text>{description&&<Body muted>{description}</Body>}</View><Icon name="chevron-forward" size={19} color={C.muted}/></TouchableOpacity>;}
export function ScreenHead({title,back,right,rightPress}){return <View style={[S.between,{marginBottom:3,minHeight:43}]}>{back?<Circle name="chevron-back" label="Voltar" onPress={back}/>:<View style={{width:43}}/>}<Text style={{fontSize:19,flex:1,textAlign:'center',color:C.dark,fontWeight:'800'}}>{title}</Text>{right?<Circle name={right} onPress={rightPress}/>:<View style={{width:43}}/>}</View>;}
export function Nav({screen,go,provider=false}){
 const list=provider?[['dashboard','Painel','home'],['jobs','Trabalhos','calendar'],['wallet','Carteira','wallet'],['providerProfile','Perfil','person']]:[['home','Início','home'],['bookings','Reservas','calendar'],['messages','Mensagens','chatbubble-ellipses'],['profile','Perfil','person']];
 return <View style={S.nav}>{list.map(([id,label,icon])=><TouchableOpacity key={id} accessibilityRole="tab" accessibilityState={{selected:screen===id}} accessibilityLabel={label} onPress={()=>go(id,true)} style={{flex:1,alignItems:'center',minHeight:52,gap:4,justifyContent:'center'}}><Icon name={icon+(screen===id?'':'-outline')} color={screen===id?C.green:C.dark} size={23}/><Text style={{fontSize:11,color:screen===id?C.green:C.dark,fontWeight:screen===id?'700':'500'}}>{label}</Text></TouchableOpacity>)}</View>;
}
